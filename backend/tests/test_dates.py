import pytest

from app.dates import clock_label, date_label, into_window
from app.sim.names import covering_nurse


def test_clock_label():
    assert clock_label(0) == "Mon 17 Aug 2026, 00:00"
    assert clock_label(60 * 24 + 14) == "Fri 16 Oct 2026, 14:00"
    assert clock_label(100 * 24 + 14) == "Wed 25 Nov 2026, 14:00"
    assert clock_label(137 * 24) == "Fri 1 Jan 2027, 00:00"


def test_date_label():
    assert date_label(60) == "16 Oct"
    assert date_label(136) == "31 Dec"


def test_into_window():
    assert into_window(24 + 9, 8, 18) == 24 + 9
    assert into_window(24 + 3, 8, 18) == 24 + 8
    assert into_window(24 + 20, 8, 18) == 48 + 8
    assert into_window(24 + 18, 8, 18) == 48 + 8


def test_covering_nurse_is_stable():
    assert covering_nurse(3) == covering_nurse(3)
    assert {covering_nurse(i) for i in range(3)} == {"Grace Okafor", "Elif Demir", "Hannah Cho"}


def test_labels_ignore_the_system_language():
    import locale
    old = locale.setlocale(locale.LC_TIME)
    try:
        for name in ("de_DE.UTF-8", "German_Germany.1252", "German"):
            try:
                locale.setlocale(locale.LC_TIME, name)
                break
            except locale.Error:
                continue
        else:
            pytest.skip("no German locale on this machine")
        assert clock_label(1454) == "Fri 16 Oct 2026, 14:00"
        assert date_label(75) == "31 Oct"
    finally:
        locale.setlocale(locale.LC_TIME, old)
