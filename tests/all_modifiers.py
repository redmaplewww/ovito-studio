import ovito_studio, warnings
from PySide6 import QtWidgets
from ovito_studio.ui.theme import apply_theme
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
import ovito.modifiers as M
w=MainWindow()  # not shown: canvases skip rendering
w.session.add_file("testdata/fcc_traj.dump")
names=[n for n in dir(M) if n.endswith("Modifier") and isinstance(getattr(M,n),type)]
fail=[]
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    for n in sorted(names):
        cls=getattr(M,n)
        try:
            mod=w.session.append_modifier(cls)
            if mod is None: raise RuntimeError("not added")
            w.command_panel.editor.set_object(mod, context={"properties": w.session.property_names()})
            app.processEvents()
            w.session.remove_modifier()
        except Exception as e:
            fail.append((n, type(e).__name__+": "+str(e)[:80]))
print("classes:", len(names))
print("failures:", len(fail))
for f in fail: print("  ", f)
print("combo data count:", sum(1 for i in range(w.command_panel.add_combo.count()) if w.command_panel.add_combo.itemData(i)))
w.close(); app.quit()
