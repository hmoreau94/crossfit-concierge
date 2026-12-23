"""Booking outcomes must reach the add-on Log tab: the concierge.* loggers have to be at INFO."""
import logging

from concierge import main


def test_configure_logging_shows_info_once():
    lg = logging.getLogger("concierge")
    before = (list(lg.handlers), lg.level, lg.propagate)
    try:
        for h in list(lg.handlers):
            lg.removeHandler(h)
        main.configure_logging()
        main.configure_logging()  # a second call must not print every line twice
        assert len(lg.handlers) == 1
        assert logging.getLogger("concierge.engine").isEnabledFor(logging.INFO)
    finally:
        for h in list(lg.handlers):
            lg.removeHandler(h)
        for h in before[0]:
            lg.addHandler(h)
        lg.setLevel(before[1])
        lg.propagate = before[2]
