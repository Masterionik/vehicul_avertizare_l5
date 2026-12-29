"""Status light support outside the graded RTE function set."""

from ioc import IOC_CH_GREEN_LED, IOC_vSetOutputPort


def set_green_led(value):
    """Drive the green status LED through the binary IOC channel."""
    IOC_vSetOutputPort(IOC_CH_GREEN_LED, value)
