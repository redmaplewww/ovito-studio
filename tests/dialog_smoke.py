import ovito_studio
from PySide6 import QtWidgets, QtCore
from ovito_studio.ui.theme import apply_theme
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
from ovito_studio.ui.dialogs import RenderDialog, FeatureMatrixDialog
w=MainWindow(); w.show(); w.session.add_file("testdata/fcc_traj.dump"); w.grid.fit_all()
w.inspector.tabs.setCurrentIndex(1)
def step1():
    w.grab().save("ui_types.png"); print("types shot")
    global rd; rd=RenderDialog(w.session,w); rd.show()
def step2():
    rd.grab().save("dlg_render.png"); print("render dlg shot")
    rd.path_edit.setText("testdata/dialog_render.png")
    rd.width_spin.setValue(640); rd.height_spin.setValue(480)
    rd._render_image(); print("dialog render exists")
    rd.close()
    global fm; fm=FeatureMatrixDialog(w); fm.show()
def step3():
    fm.grab().save("dlg_matrix.png"); print("matrix shot")
    fm.close(); w.close(); app.quit()
QtCore.QTimer.singleShot(2500, step1)
QtCore.QTimer.singleShot(4000, step2)
QtCore.QTimer.singleShot(5500, step3)
app.exec(); print("exit")
