"""Plain Text Serial protocol and command watchdog, independent of ROS."""
import math

FULL_SCALE = 2047


def motor_frame(channel, value):
    if channel not in (1, 2):
        raise ValueError('invalid motor channel')
    if not isinstance(value, int) or not -FULL_SCALE <= value <= FULL_SCALE:
        raise ValueError('invalid motor output')
    return f'M{channel}: {value}\r\n'.encode('ascii')


class CommandGuard:
    """Fresh normalized commands only; explicit arm after a timeout."""
    def __init__(self, max_output=0.2, timeout=0.3, arm_timeout=10.0):
        if not math.isfinite(max_output) or not 0 < max_output <= 1:
            raise ValueError('max_output must be in (0, 1]')
        if not all(math.isfinite(t) and t > 0 for t in (timeout, arm_timeout)):
            raise ValueError('timeouts must be finite and positive')
        self.max_output = max_output
        self.timeout = timeout
        self.arm_timeout = arm_timeout
        self.disarm()

    def disarm(self):
        self.armed = False
        self.deadline = 0.0
        self.value = 0

    def arm(self, now):
        self.disarm()
        self.armed = True
        self.deadline = now + self.arm_timeout

    def output(self, now):
        if self.armed and now >= self.deadline:
            self.disarm()
        return self.value if self.armed else 0

    def accept(self, command, now):
        self.output(now)
        if not math.isfinite(command) or not -1.0 <= command <= 1.0:
            self.disarm()
            return False
        if not self.armed:
            return False
        limit = int(FULL_SCALE * self.max_output)
        self.value = max(-limit, min(limit, round(command * FULL_SCALE)))
        self.deadline = now + self.timeout
        return True


class Sabertooth:
    """Write-only transport; serial errors propagate to caller."""
    def __init__(self, port, baudrate=9600):
        import serial
        self.serial = serial.Serial(
            port, baudrate=baudrate, timeout=0, write_timeout=0.1,
            exclusive=True, xonxoff=False, rtscts=False, dsrdtr=False)

    def set_motor(self, channel, value):
        frame = motor_frame(channel, value)
        if self.serial.write(frame) != len(frame):
            raise OSError('incomplete Sabertooth serial write')

    def close(self):
        self.serial.close()
