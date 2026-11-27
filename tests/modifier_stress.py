import ovito_studio
from PySide6 import QtWidgets, QtCore
from ovito_studio.ui.theme import apply_theme
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
import ovito.modifiers as M
w=MainWindow(); w.show(); w.session.add_file("testdata/fcc_traj.dump")
classes=[M.SliceModifier, M.CoordinationAnalysisModifier, M.VoronoiAnalysisModifier,
         M.SpatialBinningModifier, M.TimeAveragingModifier, M.TimeSeriesModifier,
         M.PythonScriptModifier, M.BaderChargeIntegrationModifier, M.FindRingsModifier,
         M.ConstructSurfaceModifier, M.DislocationAnalysisModifier, M.ExpressionSelectionModifier,
         M.ComputePropertyModifier, M.SelectTypeModifier, M.ReplicateModifier]
for cls in classes:
    try:
        mod=w.session.append_modifier(cls)
        w.command_panel.editor.set_object(mod, context={"properties": w.session.property_names()})
        app.processEvents()
        n=len(w.command_panel.editor.findChildren(QtWidgets.QWidget))
        print(f"{cls.__name__:40s} editor_widgets={n}")
        w.session.remove_modifier()
        app.processEvents()
    except Exception as e:
        import traceback; print(cls.__name__, "FAILED", e); traceback.print_exc()
# enum edit test
m=w.session.append_modifier(M.ConstructSurfaceModifier)
ed=w.command_panel.editor
combos=ed.findChildren(QtWidgets.QComboBox)
print("combos:", [[c.itemText(i) for i in range(c.count())] for c in combos])
try:
    c=[c for c in combos if c.count()>1][0]
    c.setCurrentIndex(1); app.processEvents()
    print("method now:", m.method)
except Exception as e: print("enum edit err", e)
w.close(); app.quit()
