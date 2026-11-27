import ovito_studio
from PySide6 import QtWidgets, QtCore
from ovito_studio.ui.theme import apply_theme
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
import ovito.modifiers as M
w=MainWindow(); w.show()
w.session.add_file("testdata/fcc_traj.dump")
w.session.add_file("testdata/fcc108.xyz")
w.grid.fit_all(); w._update_frame_range(); w._rebuild_pipe_combo()
print("pipelines", len(w.session.pipelines), "combo", w.pipe_combo.count())
# add via the searchable Add-modification popup
cb=w.command_panel.add_combo
cb.modifier_chosen.emit(M.SliceModifier)
print("modifiers on current:", len(w.session.current.modifiers))
def shot():
    w.grab().save("ui_multi.png"); print("saved"); w.close(); app.quit()
QtCore.QTimer.singleShot(3500, shot); app.exec()
