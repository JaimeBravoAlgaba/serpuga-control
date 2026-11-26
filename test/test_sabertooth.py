import pytest
from serpuga_control.sabertooth import CommandGuard, motor_frame


def test_frames():
    assert motor_frame(1, 2047) == b'M1: 2047\r\n'
    assert motor_frame(1, -123) == b'M1: -123\r\n'
    assert motor_frame(2, 0) == b'M2: 0\r\n'
    with pytest.raises(ValueError):
        motor_frame(1, 2048)


def test_startup_and_clamp():
    guard = CommandGuard()
    assert not guard.accept(1.0, 0.0)
    assert guard.output(0.0) == 0
    guard.arm(1.0)
    assert guard.accept(1.0, 1.1)
    assert guard.output(1.2) == 409
    assert guard.accept(-1.0, 1.2)
    assert guard.output(1.3) == -409


def test_watchdog_requires_rearm():
    guard = CommandGuard()
    guard.arm(0.0)
    guard.accept(0.1, 0.1)
    assert guard.output(0.5) == 0
    assert not guard.armed
    assert not guard.accept(0.1, 0.6)
    guard.arm(1.0)
    assert guard.output(1.0) == 0
    assert guard.accept(0.1, 1.1)


@pytest.mark.parametrize('invalid', [float('nan'), float('inf'), 1.1, -1.1])
def test_invalid_disarms(invalid):
    guard = CommandGuard()
    guard.arm(0.0)
    guard.accept(0.1, 0.1)
    assert not guard.accept(invalid, 0.2)
    assert not guard.armed
    assert guard.output(0.2) == 0


def test_arm_expiry():
    guard = CommandGuard()
    guard.arm(0.0)
    assert not guard.accept(0.1, 10.1)
    assert not guard.armed
