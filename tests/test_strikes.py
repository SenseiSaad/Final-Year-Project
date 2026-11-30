"""Business-day absence counting."""
import datetime

from workspace import strikes


def test_business_days_skip_weekends():
    days = strikes.business_days(datetime.date(2026, 11, 27), datetime.date(2026, 12, 2))  # Fri to Wed
    assert [d.isoformat() for d in days] == ["2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02"]


def test_month_bounds():
    assert strikes.month_bounds("2026-02") == (datetime.date(2026, 2, 1), datetime.date(2026, 2, 28))
    assert strikes.month_bounds("2028-02")[1] == datetime.date(2028, 2, 29)


def test_rules_match_the_proposal():
    assert strikes.ABSENCES_PER_STRIKE == 3 and strikes.STRIKES_TO_FREEZE == 3
