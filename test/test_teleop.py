import pytest
from serpuga_control.teleop import decode, RisingEdge


def joy(y=0.0, l2=0.0, x=0):
    return [0.0, y, 0.0, 0.0, l2, 0.0], [x]


@pytest.mark.parametrize('y,expected', [(1.0, 1.0), (-1.0, -1.0),
    (0.04, 0.0), (0.525, 0.5), (0.0, 0.0)])
def test_axis(y, expected):
    assert decode(*joy(y))[0] == pytest.approx(expected)


def test_toggle_mapping():
    assert decode(*joy(0.7, -1.0, 1))[1]
    assert not decode(*joy(0.7, 0.0, 1))[1]
    assert not decode(*joy(0.7, -1.0, 0))[1]
    assert decode(*joy(1.0), invert=True, max_output=0.3)[0] == -0.3


def test_edge():
    edge = RisingEdge()
    assert not edge.update(True)
    assert not edge.update(False)
    assert edge.update(True)
    assert not edge.update(True)
    assert not edge.update(False)
    assert edge.update(True)
    edge.reset()
    assert not edge.update(True)
    assert not edge.update(False)
    assert edge.update(True)


@pytest.mark.parametrize('axes,buttons', [([], []), ([0.0]*6, []),
    ([0.0, float('nan'), 0.0, 0.0, 0.0], [0])])
def test_invalid(axes, buttons):
    with pytest.raises(ValueError):
        decode(axes, buttons)
