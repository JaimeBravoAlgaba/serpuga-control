"""Pure PS4 mapping helpers, independent of ROS."""
import math


def decode(axes, buttons, motor_axis=1, trigger_axis=4, button=0,
           trigger_threshold=0.8, trigger_sign=-1.0, deadzone=0.05,
           invert=False, max_output=1.0):
    if min(motor_axis, trigger_axis, button) < 0:
        raise ValueError('negative mapping index')
    if max(motor_axis, trigger_axis) >= len(axes) or button >= len(buttons):
        raise ValueError('missing joystick axes or buttons')
    motor, trigger = axes[motor_axis], axes[trigger_axis]
    if not all(math.isfinite(x) and -1.0 <= x <= 1.0 for x in (motor, trigger)):
        raise ValueError('invalid joystick axis')
    if buttons[button] not in (0, 1):
        raise ValueError('invalid button')
    value = math.copysign(max(0.0, abs(motor) - deadzone) / (1.0 - deadzone), motor)
    return (-value if invert else value) * max_output, (
        trigger * trigger_sign >= trigger_threshold and buttons[button] == 1)


class RisingEdge:
    """Require release on startup or after a disconnect."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.released = False
        self.previous = False

    def update(self, pressed):
        edge = self.released and pressed and not self.previous
        if not pressed:
            self.released = True
        self.previous = pressed
        return edge
