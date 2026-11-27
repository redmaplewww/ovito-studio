import ovito_studio
from PySide6 import QtWidgets, QtCore
from ovito_studio.ui.theme import apply_theme
from ovito.modifiers import PolyhedralTemplateMatchingModifier
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
w=MainWindow(); w.show()
def load():
    w.session.add_file("testdata/fcc_traj.dump"); w.grid.fit_all()
    w._update_frame_range(); w._rebuild_pipe_combo()
def shot1():
    w.grab().save("ui_v3_source.png"); print("shot1")
def addmod():
    w.session.append_modifier(PolyhedralTemplateMatchingModifier)
def shot2():
    w.grab().save("ui_v3_mod.png"); print("shot2")
    w.close(); app.quit()
QtCore.QTimer.singleShot(700, load)
QtCore.QTimer.singleShot(3200, shot1)
QtCore.QTimer.singleShot(3600, addmod)
QtCore.QTimer.singleShot(6000, shot2)
app.exec(); print("exit")
