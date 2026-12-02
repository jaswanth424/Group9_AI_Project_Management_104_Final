from app.dates import clock_label, date_label, into_window
from app.sim.names import covering_nurse


def test_clock_label():
    assert clock_label(0) == "Mon 5 Oct 2026, 00:00"
    assert clock_label(60 * 24 + 14) == "Fri 4 Dec 2026, 14:00"
    assert clock_label(88 * 24) == "Fri 1 Jan 2027, 00:00"


def test_date_label():
    assert date_label(60) == "4 Dec"
    assert date_label(87) == "31 Dec"


def test_into_window():
    assert into_window(24 + 9, 8, 18) == 24 + 9
    assert into_window(24 + 3, 8, 18) == 24 + 8
    assert into_window(24 + 20, 8, 18) == 48 + 8
    assert into_window(24 + 18, 8, 18) == 48 + 8


def test_covering_nurse_is_stable():
    assert covering_nurse(3) == covering_nurse(3)
    assert {covering_nurse(i) for i in range(3)} == {"Grace Okafor", "Elif Demir", "Hannah Cho"}
