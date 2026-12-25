from datetime import UTC, datetime

from sqlmodel import Session

from prometheus.api import update

RELEASES = [
    {"tag_name": "v0.9.0"},
    {"tag_name": "v0.10.0"},
    {"tag_name": "v2.0.0-rc.1"},
    {"tag_name": "v3.0.0", "prerelease": True},
    {"tag_name": "v4.0.0", "draft": True},
    {"tag_name": "nightly"},
]


def test_latest_release_is_the_highest_full_release():
    assert update._latest_release(RELEASES) == "v0.10.0"
    assert update._latest_release([]) is None


def test_update_is_available_only_for_a_newer_version(admin, monkeypatch):
    monkeypatch.setattr(update, "__version__", "0.2.0")
    with Session(admin.app.state.db.engine) as db:
        for latest, newer in (("v0.2.0", False), ("v0.1.9", False), ("v0.10.0", True)):
            update._set_setting(db, update.LATEST_KEY, latest)
            assert update.current_status(db).update_available is newer


def test_a_run_from_source_is_never_out_of_date(admin, monkeypatch):
    monkeypatch.setattr(update, "__version__", "dev")
    with Session(admin.app.state.db.engine) as db:
        update._set_setting(db, update.LATEST_KEY, "v9.0.0")
        assert update.current_status(db).update_available is False


def test_daily_check_is_due_when_on_and_a_day_old(admin):
    with Session(admin.app.state.db.engine) as db:
        assert not update.check_due(db)
        update.save_enabled(db, True)
        assert update.check_due(db)
        update._set_setting(db, update.LAST_CHECKED_KEY, datetime.now(UTC).isoformat())
        assert not update.check_due(db)
        old = datetime.now(UTC) - update.CHECK_EVERY
        update._set_setting(db, update.LAST_CHECKED_KEY, old.isoformat())
        assert update.check_due(db)
