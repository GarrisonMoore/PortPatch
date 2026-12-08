from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QLabel

class CRTScreenLabel(QLabel):
    """
    QLabel styled like a curved phosphor CRT monitor with subtle horizontal scanlines.
    """
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(QColor(0, 0, 0, 55))
        for y in range(2, self.height(), 3):
            painter.drawLine(0, y, self.width(), y)