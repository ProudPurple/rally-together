"""The bridge between React and Python.

``Api`` is passed to pywebview as ``js_api``; React calls its methods through
``window.pywebview.api``. The public method list is the contract with
``frontend/src/api/types.ts`` and ``frontend/src/api/mock.ts``: change all three together.
pywebview exposes every public attribute, so all state is kept in underscore attributes.
"""

from __future__ import annotations

import functools
import logging
import webbrowser
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict

from sqlalchemy.orm import Session

from backend.db.models import Shift
from backend.db.repositories import ACTIVE_SIGNUP, SignupRepo, UserRepo
from backend.db.session import Database
from backend.errors import AppError, ErrorCode
from backend.events import EventBus
from backend.scrapers import csv_import
from backend.services import (
    backup,
    dashboard,
    demo,
    diagnostics,
    events_admin,
    exports,
    forecast,
    goals,
    health,
    help_assistant,
    hours,
    kiosk,
    ledger,
    matching,
    opportunities,
    organizer,
    profile,
    reports,
    signups,
    sources,
)
from backend.services import validation as v
from backend.services.secrets import KeyringSecretStore, MemorySecretStore
from backend.services.settings_store import SettingsStore
from backend.services.sync import SyncService

log = logging.getLogger(__name__)

DESKTOP_SIZE = (1280, 820)
# Close to a large phone (430 x 932 points), less the window's title bar.
MOBILE_SIZE = (430, 900)


def window_size(mobile: bool) -> tuple[int, int]:
    """The window size for mobile view or the normal desktop layout."""
    return MOBILE_SIZE if mobile else DESKTOP_SIZE


APP_VERSION = "0.8.0"


class ErrorBody(TypedDict):
    """The ``error`` part of a failed envelope."""

    code: str
    message: str
    field: str | None


def _ok(data: Any) -> dict[str, Any]:  # noqa: ANN401 - envelope carries any JSON value
    """Wrap a successful result in the bridge envelope."""
    return {"ok": True, "data": data}


def _err(
    code: str, message: str, field: str | None = None, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Wrap a failure in the bridge envelope (``details`` only when there are any)."""
    body: dict[str, Any] = {"code": code, "message": message, "field": field}
    if details:
        body["details"] = details
    return {"ok": False, "error": body}


def bridge_method(fn: Callable[..., Any]) -> Callable[..., dict[str, Any]]:
    """Decorate an ``Api`` method so it always returns an envelope.

    ``AppError`` becomes a friendly error; anything else is logged and returned as
    ``INTERNAL`` so the UI never sees a raw traceback.
    """

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:  # noqa: ANN401
        try:
            return _ok(fn(*args, **kwargs))
        except AppError as exc:
            return _err(exc.code, exc.message, exc.field, exc.details)
        except Exception:
            log.exception("Unhandled error in bridge method %s", fn.__name__)
            return _err(ErrorCode.INTERNAL, "Something went wrong. Please try again.")

    return wrapper


class Api:
    """Methods React can call. Each one is thin: validate, call one service, wrap."""

    def __init__(
        self,
        db: Database,
        settings: SettingsStore,
        bus: EventBus,
        sync: SyncService | None = None,
        secrets: KeyringSecretStore | MemorySecretStore | None = None,
        on_sources_changed: Callable[[], None] | None = None,
        log_path: Path | None = None,
    ) -> None:
        """Wire services. ``_window`` is set by main.py once the window exists."""
        self._db = db
        self._settings = settings
        self._bus = bus
        self._secrets = secrets or MemorySecretStore()
        self._sync = sync or SyncService(db, bus, self._secrets)
        self._on_sources_changed = on_sources_changed or (lambda: None)
        self._log_path = log_path
        self._window: Any = None
        self._launch_route: str | None = None  # set by main.py from a rallytogether:// link

    def _run[T](self, fn: Callable[[Session], T]) -> T:
        with self._db.session() as s:
            return fn(s)

    # ----- App -----

    @bridge_method
    def ping(self) -> str:
        """Health check."""
        return "pong"

    @bridge_method
    def get_app_state(self) -> dict[str, Any]:
        """What the shell needs at startup: setup status, mode, demo flag."""
        settings = self._settings.get()

        def read(s: Session) -> dict[str, Any]:
            me = UserRepo(s).local_profile()
            return {
                "version": APP_VERSION,
                "has_profile": me is not None,
                "setup_complete": profile.setup_complete(s),
                "display_name": me.display_name if me else None,
                "demo": bool(me and me.settings.get("demo")),
                "mode": settings["mode"],
                "offline": self._sync.offline,
                "needs_repair": health.needing_repair(s),
            }

        return self._run(read)

    @bridge_method
    def set_mode(self, mode: str) -> dict[str, Any]:
        """Switch between Volunteer and Organizer mode."""
        return self._settings.update({"mode": mode})

    @bridge_method
    def get_settings(self) -> dict[str, Any]:
        """Return display and sync settings."""
        return self._settings.get()

    @bridge_method
    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        """Validate and save a settings patch."""
        result = self._settings.update(patch or {})
        if "sync_interval_minutes" in (patch or {}):
            self._on_sources_changed()
        if "mobile_view" in (patch or {}) and self._window is not None:
            # Mobile view shows the app at phone size, so the page's own small-screen
            # layout applies exactly as it would on a phone.
            width, height = window_size(result["mobile_view"])
            try:
                self._window.resize(width, height)
            except Exception:  # noqa: BLE001 - a window that can't resize still switches layout
                log.warning("Couldn't resize the window for mobile view", exc_info=True)
        return result

    @bridge_method
    def load_demo_data(self) -> bool:
        """Seed the fictional demo data into an empty database."""
        self._run(demo.load)
        self._on_sources_changed()
        return True

    @bridge_method
    def reset_demo_data(self) -> bool:
        """Replace everything with a fresh copy of the demo data."""
        self._run(demo.reset)
        self._on_sources_changed()
        return True

    @bridge_method
    def set_demo_mode(self, enabled: bool) -> bool:
        """Turn demo mode on (load demo data) or off (remove only the demo data)."""
        result = self._run(lambda s: demo.set_enabled(s, bool(enabled)))
        self._on_sources_changed()
        return result

    # ----- Backup and diagnostics -----

    @bridge_method
    def backup_data(self, password: str) -> dict[str, Any]:
        """Save an encrypted backup of everything (except keychain secrets)."""
        data = backup.create(self._db, self._settings, str(password or ""))
        return self._save_bytes(f"rally-backup-{datetime.now():%Y-%m-%d}.rallybackup", data)

    @bridge_method
    def restore_data(self, password: str, path: str | None = None) -> dict[str, Any]:
        """Restore from a backup file (asks for the file when ``path`` is empty)."""
        if not str(password or ""):
            v.fail(v.Rule.REQUIRED, "Enter the backup's password.", "password")
        chosen = path or self._open_dialog("backup")
        if not chosen:
            return {"restored": False, "cancelled": True}
        file = Path(chosen)
        if not file.is_file():
            v.fail(v.Rule.REQUIRED, "Choose a backup file.", "path")
        result = backup.restore(self._db, self._settings, file.read_bytes(), str(password))
        self._on_sources_changed()
        self._bus.emit("data.restored", {})
        return {**result, "cancelled": False}

    @bridge_method
    def get_diagnostics(self) -> dict[str, str]:
        """Plain-text diagnostics for "Copy diagnostics" (secrets masked)."""
        text = self._run(
            lambda s: diagnostics.report(
                self._db,
                s,
                version=APP_VERSION,
                settings=self._settings.get(),
                offline=self._sync.offline,
                log_path=self._log_path,
            )
        )
        return {"text": text}

    @bridge_method
    def send_test_event(self) -> bool:
        """Push a test event so the UI can show that Python-to-window events work."""
        self._bus.emit("test.ping", {"message": "Test notification from Python"})
        return True

    @bridge_method
    def open_external(self, url: str) -> bool:
        """Open an https link in the system browser (never inside the app window)."""
        webbrowser.open(v.https_url(url))
        return True

    @bridge_method
    def pick_file(self, kind: str) -> str | None:
        """Show an Open dialog for a CSV, ICS or backup file and return the chosen path."""
        return self._open_dialog(kind)

    def _open_dialog(self, kind: str) -> str | None:
        """The Open dialog itself, shared by bridge methods that need a file."""
        import webview

        if self._window is None:
            raise AppError(ErrorCode.CONFLICT, "File picking needs the desktop app.")
        types = {
            "csv": ("CSV files (*.csv)",),
            "ics": ("Calendar files (*.ics)",),
            "backup": ("Rally Together backups (*.rallybackup)",),
        }
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG, file_types=types.get(kind, ("All files (*.*)",))
        )
        return str(result[0]) if result else None

    def _save_text(self, filename: str, content: str) -> dict[str, Any]:
        """Ask where to save (desktop) or fall back to the Downloads folder."""
        path: Path | None = None
        if self._window is not None:
            import webview

            result = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename=filename)
            if not result:
                return {"path": None, "cancelled": True}
            path = Path(result if isinstance(result, str) else result[0])
        else:
            path = Path.home() / "Downloads" / filename
        path.write_text(content, encoding="utf-8")
        return {"path": str(path), "cancelled": False}

    def _save_bytes(self, filename: str, content: bytes) -> dict[str, Any]:
        """Like `_save_text` for binary files (PDF, CSV with a byte-order mark)."""
        path: Path | None = None
        if self._window is not None:
            import webview

            result = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename=filename)
            if not result:
                return {"path": None, "cancelled": True}
            path = Path(result if isinstance(result, str) else result[0])
        else:
            path = Path.home() / "Downloads" / filename
        path.write_bytes(content)
        return {"path": str(path), "cancelled": False}

    # ----- Profile -----

    @bridge_method
    def get_profile(self) -> dict[str, Any] | None:
        """Return the local profile, or null before setup."""
        return self._run(profile.get)

    @bridge_method
    def save_profile(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate and save the profile."""
        return self._run(lambda s: profile.save(s, data or {}))

    @bridge_method
    def complete_setup(self, data: dict[str, Any]) -> dict[str, Any]:
        """Save the wizard's answers and mark setup done."""
        result = self._run(lambda s: profile.complete_setup(s, data or {}))
        if (data or {}).get("role") in ("volunteer", "organizer"):
            self._settings.update({"mode": data["role"]})
        return result

    # ----- Sources -----

    @bridge_method
    def list_connector_types(self) -> list[dict[str, Any]]:
        """Return the source types the Add Source dialog offers."""
        return sources.connector_types()

    @bridge_method
    def list_sources(self) -> list[dict[str, Any]]:
        """Return connected sources with health."""
        return self._run(sources.list_sources)

    @bridge_method
    def preview_csv(self, path: str) -> dict[str, Any]:
        """Headers, sample rows and a suggested column mapping for a CSV file."""
        return csv_import.preview(path)

    @bridge_method
    def add_source(self, source_type: str, config: dict[str, Any]) -> dict[str, Any]:
        """Validate and add a source; secrets go to the keychain."""
        result = self._run(lambda s: sources.add(s, source_type, dict(config or {}), self._secrets))
        self._on_sources_changed()
        return result

    @bridge_method
    def remove_source(self, source_id: int) -> bool:
        """Remove a source (its shifts are kept and marked removed)."""
        self._run(lambda s: sources.remove(s, int(source_id), self._secrets))
        self._on_sources_changed()
        return True

    @bridge_method
    def sync_source(self, source_id: int) -> dict[str, Any]:
        """Sync one source now."""
        return self._sync.sync_source(int(source_id)).as_dict()

    @bridge_method
    def sync_all(self) -> list[dict[str, Any]]:
        """Sync every connected source now."""
        return [r.as_dict() for r in self._sync.sync_all()]

    @bridge_method
    def repair_source(self, source_id: int, config: dict[str, Any]) -> dict[str, Any]:
        """Save a corrected link for a source that needs repair, then try it once."""
        self._run(lambda s: sources.repair(s, int(source_id), dict(config or {})))
        self._on_sources_changed()
        result = self._sync.sync_source(int(source_id))
        fresh = self._run(lambda s: health.source_health(s, int(source_id)))
        return {"source": fresh, "sync": result.as_dict(), "fixed": not result.error}

    @bridge_method
    def get_source_health(self, source_id: int) -> dict[str, Any]:
        """Live status plus the connector's fixture self-test."""
        return self._run(lambda s: health.source_health(s, int(source_id)))

    # ----- Feed -----

    @bridge_method
    def get_dashboard(self) -> dict[str, Any]:
        """Volunteer home: next shifts, goals, suggestions, alerts."""
        return self._run(dashboard.get)

    @bridge_method
    def get_feed_facets(self) -> dict[str, Any]:
        """Filter choices for the Discover panel."""
        return self._run(opportunities.facets)

    @bridge_method
    def search_opportunities(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Discover feed cards matching the filters."""
        return self._run(lambda s: opportunities.search(s, filters or {}))

    @bridge_method
    def get_opportunity(self, opportunity_id: int) -> dict[str, Any]:
        """Opportunity detail with shifts, conflicts and signup state."""
        return self._run(lambda s: opportunities.detail(s, int(opportunity_id)))

    # ----- Signups -----

    @bridge_method
    def list_my_signups(self, rng: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """The volunteer's signups in a date range."""
        return self._run(lambda s: signups.list_mine(s, rng))

    @bridge_method
    def record_signup(self, shift_id: int, confirm_conflict: bool = False) -> dict[str, Any]:
        """Record that the volunteer signed up for a shift."""
        return self._run(lambda s: signups.record(s, int(shift_id), bool(confirm_conflict)))

    @bridge_method
    def cancel_signup(self, signup_id: int) -> dict[str, Any]:
        """Cancel an upcoming signup."""
        return self._run(lambda s: signups.cancel(s, int(signup_id)))

    @bridge_method
    def check_conflicts(self, shift_id: int) -> list[dict[str, Any]]:
        """Shifts that clash with ``shift_id``."""
        return self._run(lambda s: signups.check_conflicts(s, int(shift_id)))

    @bridge_method
    def export_calendar(
        self, rng: dict[str, Any] | None = None, shift_ids: list[int] | None = None
    ) -> dict[str, Any]:
        """Save upcoming signups (or chosen shifts) as an .ics file."""

        def build(s: Session) -> str:
            if shift_ids:
                chosen = [s.get(Shift, int(i)) for i in shift_ids]
                return exports.shifts_to_ics([x for x in chosen if x is not None])
            me = profile.require_profile(s)
            start = v.parse_datetime(rng["from"], "from") if rng and rng.get("from") else None
            end = v.parse_datetime(rng["to"], "to") if rng and rng.get("to") else None
            rows = SignupRepo(s).for_user(me.id, start, end, statuses=ACTIVE_SIGNUP)
            return exports.shifts_to_ics(su.shift for su in rows)

        content = self._run(build)
        name = f"rally-shifts-{datetime.now():%Y-%m-%d}.ics"
        return {**self._save_text(name, content), "content": None}

    # ----- Hours -----

    @bridge_method
    def list_hours(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        """Hours log, totals and ledger status."""
        return self._run(lambda s: hours.list_hours(s, filters))

    @bridge_method
    def add_manual_hours(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Validate and log self-reported hours."""
        return self._run(lambda s: hours.add_manual(s, entry or {}))

    @bridge_method
    def correct_hours(self, entry_id: int, data: dict[str, Any]) -> dict[str, Any]:
        """Append a correction to an hours entry."""
        return self._run(lambda s: hours.correct(s, int(entry_id), data or {}))

    @bridge_method
    def verify_ledger(self) -> dict[str, Any]:
        """Walk the hash chain and report the first broken link."""
        report = self._run(ledger.verify)
        return {"ok": report.ok, "checked": report.checked, "broken_at_id": report.broken_at_id}

    @bridge_method
    def get_goals(self) -> list[dict[str, Any]]:
        """Goals with progress."""
        return self._run(goals.list_goals)

    @bridge_method
    def save_goal(self, goal: dict[str, Any]) -> dict[str, Any]:
        """Create or update a goal."""
        return self._run(lambda s: goals.save(s, goal or {}))

    @bridge_method
    def delete_goal(self, goal_id: int) -> bool:
        """Delete a goal."""
        self._run(lambda s: goals.delete(s, int(goal_id)))
        return True

    # ----- Organizer -----

    @bridge_method
    def list_events(self) -> list[dict[str, Any]]:
        """Organizer events with fill."""
        return self._run(organizer.list_events)

    @bridge_method
    def list_roster(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Roster with hours and reliability."""
        return self._run(lambda s: organizer.list_roster(s, filters))

    @bridge_method
    def get_org_dashboard(self) -> dict[str, Any]:
        """Organizer metrics."""
        return self._run(organizer.dashboard)

    @bridge_method
    def list_orgs(self) -> list[dict[str, Any]]:
        """Organizations, for the event form."""
        return self._run(events_admin.list_orgs)

    @bridge_method
    def get_event(self, event_id: int) -> dict[str, Any]:
        """One event with its shifts and who is signed up."""
        return self._run(lambda s: events_admin.event_detail(s, int(event_id)))

    @bridge_method
    def save_event(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create or update an event."""
        return self._run(lambda s: events_admin.save_event(s, dict(data or {})))

    @bridge_method
    def duplicate_event(self, event_id: int, days: int = 7) -> dict[str, Any]:
        """Copy an event and its shifts a number of days later."""
        return self._run(lambda s: events_admin.duplicate_event(s, int(event_id), int(days)))

    @bridge_method
    def save_shift(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create or update a shift; returns the event it belongs to."""
        return self._run(lambda s: events_admin.save_shift(s, dict(data or {})))

    @bridge_method
    def import_sheet(self, source_type: str, config: dict[str, Any]) -> dict[str, Any]:
        """Import an organizer's existing signup sheet as an event, then sync it once."""
        cfg = dict(config or {})
        if not str(cfg.get("event_title") or "").strip():
            raise AppError(v.Rule.REQUIRED, "Name the event this sheet is for.", "event_title")
        source = self._run(lambda s: sources.add(s, source_type, cfg, self._secrets))
        self._on_sources_changed()
        result = self._sync.sync_source(int(source["id"]))
        if result.error:
            raise AppError(ErrorCode.SOURCE_FAILED, result.error)
        return {"source": source, "sync": result.as_dict()}

    @bridge_method
    def get_person(self, user_id: int) -> dict[str, Any]:
        """A roster person with signups, hours (and who verified them) and reliability."""
        return self._run(lambda s: events_admin.person_detail(s, int(user_id)))

    @bridge_method
    def mark_attendance(self, signup_id: int, status: str) -> dict[str, Any]:
        """Record attended or no-show; attended credits verified hours."""
        return self._run(lambda s: events_admin.mark_attendance(s, int(signup_id), str(status)))

    @bridge_method
    def verify_hours(self, entry_id: int) -> dict[str, Any]:
        """Confirm someone's self-reported hours."""
        return self._run(lambda s: events_admin.verify_hours(s, int(entry_id)))

    @bridge_method
    def get_forecast(self, event_id: int) -> list[dict[str, Any]]:
        """Projected fill and at-risk flags for an event's upcoming shifts."""
        return self._run(lambda s: forecast.for_event(s, int(event_id)))

    @bridge_method
    def suggest_volunteers(self, shift_id: int) -> dict[str, Any]:
        """The top 10 roster matches for a shift, with reasons."""
        return self._run(lambda s: matching.suggest(s, int(shift_id)))

    @bridge_method
    def assign_volunteer(self, shift_id: int, user_id: int) -> dict[str, Any]:
        """Add a matched person to a Rally-run or demo shift."""
        return self._run(
            lambda s: matching.assign(s, int(shift_id), int(user_id), events_admin.actor_name(s))
        )

    @bridge_method
    def kiosk_qr_codes(self) -> list[dict[str, Any]]:
        """An automatic check-in QR code for each event happening today."""
        return self._run(kiosk.event_qr_codes)

    @bridge_method
    def get_checkin(self, event_id: int) -> dict[str, Any]:
        """The check-in screen a scanned QR code opens: the event and the user's shift."""
        return self._run(lambda s: kiosk.checkin_info(s, int(event_id)))

    @bridge_method
    def self_check_in(self, event_id: int) -> dict[str, Any]:
        """Check the person using the app in for their shift at this event."""
        return self._run(lambda s: kiosk.self_check_in(s, int(event_id)))

    @bridge_method
    def take_launch_route(self) -> str | None:
        """The screen a rallytogether:// link asked for when the app started, once."""
        route, self._launch_route = self._launch_route, None
        return route

    @bridge_method
    def kiosk_search(self, text: str = "") -> list[dict[str, Any]]:
        """Today's signups whose name matches."""
        return self._run(lambda s: kiosk.search(s, str(text or "")))

    @bridge_method
    def kiosk_check_in(self, signup_id: int) -> dict[str, Any]:
        """Check someone in; their hours are verified by the kiosk."""
        return self._run(lambda s: kiosk.check_in(s, int(signup_id)))

    @bridge_method
    def kiosk_undo(self, signup_id: int) -> dict[str, Any]:
        """Undo a check-in."""
        return self._run(lambda s: kiosk.undo(s, int(signup_id)))

    # ----- Help -----

    @bridge_method
    def list_help_articles(self) -> list[dict[str, Any]]:
        """Every help article (title, summary, screens)."""
        return help_assistant.list_articles()

    @bridge_method
    def get_help_article(self, slug: str) -> dict[str, Any]:
        """One article with its Markdown body."""
        article = help_assistant.get_article(str(slug))
        if article is None:
            raise AppError(ErrorCode.NOT_FOUND, "That help article was not found.")
        return article

    @bridge_method
    def search_help(self, text: str) -> list[dict[str, Any]]:
        """Articles ranked by TF-IDF match, with the best paragraph as a snippet."""
        return help_assistant.search(str(text or ""))

    @bridge_method
    def ask_help(self, question: str) -> dict[str, Any]:
        """The paragraph that best answers a question, or found=false."""
        v.text_len(str(question or ""), "question", "Question", 300)
        return help_assistant.ask(str(question or ""))

    # ----- Reports -----

    @bridge_method
    def report_catalog(self) -> list[dict[str, Any]]:
        """Report types with their group-by options and metrics."""
        return reports.catalog()

    @bridge_method
    def run_report(self, spec: dict[str, Any]) -> dict[str, Any]:
        """Validate and run a report spec."""
        return self._run(lambda s: reports.run(s, spec or {}))

    @bridge_method
    def list_report_presets(self) -> list[dict[str, Any]]:
        """Saved report presets."""
        return self._run(reports.list_presets)

    @bridge_method
    def save_report_preset(
        self, name: str, spec: dict[str, Any], preset_id: int | None = None
    ) -> dict[str, Any]:
        """Save the whole spec under a name."""
        return self._run(lambda s: reports.save_preset(s, name, spec or {}, preset_id))

    @bridge_method
    def delete_report_preset(self, preset_id: int) -> None:
        """Delete a saved preset."""
        self._run(lambda s: reports.delete_preset(s, int(preset_id)))

    @bridge_method
    def export_report(self, spec: dict[str, Any], fmt: str) -> dict[str, Any]:
        """Run a report and save it as CSV or PDF."""
        if fmt not in ("csv", "pdf"):
            v.fail(v.Rule.INVALID_CHOICE, "Choose CSV or PDF.", "format")
        result = self._run(lambda s: reports.run(s, spec or {}))
        data = exports.report_csv(result) if fmt == "csv" else exports.report_pdf(result)
        slug = result["spec"]["type"].replace("_", "-")
        return self._save_bytes(f"rally-{slug}-{datetime.now():%Y-%m-%d}.{fmt}", data)

    @bridge_method
    def export_service_letter(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        """Save a service letter PDF of the profile's hours."""
        data = self._run(lambda s: reports.service_letter(s, filters or {}))
        return self._save_bytes(f"rally-service-letter-{datetime.now():%Y-%m-%d}.pdf", data)
