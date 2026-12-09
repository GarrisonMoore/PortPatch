"""
Simulates a hanging physical cable using Verlet integration (Position-based particle physics)

Calculates velocity by comparing previous position to current position,
Infers the next position based on current position and velocity


Google Gemini did the math for this. I would outsource this kind of thing to another person in the future.
"""
import math
from PySide6.QtGui import QPainterPath
from PySide6.QtCore import QPoint, QPointF

# Rope Constants
NUM_NODES = 22
GRAVITY = 0.55
DAMPING = 0.985
SLACK_FACTOR = 1.14
CONSTRAINT_ITERS = 6
MAX_VELOCITY = 22.0

REPULSION_RADIUS = 75.0
REPULSION_FORCE = 4.5

class RopeSimulation:
    """
    Verlet-integrated chain of particles representing a physical patch cable.
    """
    def __init__(self, p1: QPointF, p2: QPointF):
        self.nodes: list[QPointF] = []
        self.old_nodes: list[QPointF] = []
        self.segment_len = 10.0
        self.reset(p1, p2)

    def reset(self, p1: QPointF, p2: QPointF):
        """
        Places all nodes along a parabolic arc between p1 and p2 with zero initial velocity
        """
        dist = math.hypot(p2.x() - p1.x(), p2.y() - p1.y())
        total_len = max(60.0, dist * SLACK_FACTOR)
        self.segment_len = total_len / (NUM_NODES - 1)

        self.nodes.clear()
        self.old_nodes.clear()
        for i in range(NUM_NODES):
            t = i / (NUM_NODES - 1)
            # Initial parabolic sag so cables don't snap violently on creation
            sag = math.sin(t * math.pi) * (total_len * 0.18)
            pt = QPointF(
                p1.x() + (p2.x() - p1.x()) * t,
                p1.y() + (p2.y() - p1.y()) * t + sag
            )
            self.nodes.append(pt)
            self.old_nodes.append(QPointF(pt))

    def step(self, p1: QPointF, p2: QPointF, hover_pos: QPoint | None):
        """
        Advances the rope simulation by 1 frame
        1. Integrates inertia, gravity, and cursor repulsion on interior nodes
        2. Pins endpoints to p1 / p2 and relaxes inter-node distances iteratively
        """
        # Update segment length smoothly if window resizes
        dist = math.hypot(p2.x() - p1.x(), p2.y() - p1.y())
        target_seg = max(60.0, dist * SLACK_FACTOR) / (NUM_NODES - 1)
        self.segment_len += (target_seg - self.segment_len) * 0.15

        # Verlet integration + gravity + cursor repulsion on interior nodes
        for i in range(1, NUM_NODES - 1):
            curr = self.nodes[i]
            old = self.old_nodes[i]

            vx = max(-MAX_VELOCITY, min(MAX_VELOCITY, (curr.x() - old.x()) * DAMPING))
            vy = max(-MAX_VELOCITY, min(MAX_VELOCITY, (curr.y() - old.y()) * DAMPING + GRAVITY))

            nx = curr.x() + vx
            ny = curr.y() + vy

            if hover_pos is not None:
                dx = nx - hover_pos.x()
                dy = ny - hover_pos.y()
                d = math.hypot(dx, dy)
                if 0.001 < d < REPULSION_RADIUS:
                    falloff = 1.0 - (d / REPULSION_RADIUS)
                    nx += (dx / d) * REPULSION_FORCE * falloff
                    ny += (dy / d) * REPULSION_FORCE * falloff

            self.old_nodes[i] = QPointF(curr)
            self.nodes[i] = QPointF(nx, ny)

        # Enforce fixed endpoints and distance constraints
        for _ in range(CONSTRAINT_ITERS):
            self.nodes[0] = QPointF(p1)
            self.nodes[-1] = QPointF(p2)

            for i in range(NUM_NODES - 1):
                a = self.nodes[i]
                b = self.nodes[i + 1]
                dx = b.x() - a.x()
                dy = b.y() - a.y()
                d = math.hypot(dx, dy)
                if d < 0.0001:
                    continue

                diff = (self.segment_len - d) / d
                offset_x = dx * diff * 0.5
                offset_y = dy * diff * 0.5

                if i != 0:
                    self.nodes[i] = QPointF(a.x() - offset_x, a.y() - offset_y)
                if i + 1 != NUM_NODES - 1:
                    self.nodes[i + 1] = QPointF(b.x() + offset_x, b.y() + offset_y)

    def build_smooth_path(self) -> QPainterPath:
        """
        Converts the discrete particle chain into a smooth QPainterPath
        by chaining quadratic bezier curves through the midpoints between nodes
        """
        path = QPainterPath()
        path.moveTo(self.nodes[0])
        for i in range(1, NUM_NODES - 1):
            mid = QPointF(
                (self.nodes[i].x() + self.nodes[i + 1].x()) * 0.5,
                (self.nodes[i].y() + self.nodes[i + 1].y()) * 0.5
            )
            path.quadTo(self.nodes[i], mid)
        path.lineTo(self.nodes[-1])
        return path