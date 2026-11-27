import time, os
import ovito_studio
from PySide6 import QtWidgets
from ovito_studio.ui.theme import apply_theme
app=QtWidgets.QApplication([]); apply_theme(app,"light")
from ovito_studio.ui.main_window import MainWindow
from ovito.vis import OpenGLRenderer, TachyonRenderer, OSPRayRenderer
from ovito_studio.core.guard import busy
w=MainWindow(); w.show(); w.session.add_file("testdata/fcc_traj.dump"); w.grid.fit_all()
app.processEvents()
vp=w.session.viewport
for name,R in (("gl",OpenGLRenderer),("tachyon",TachyonRenderer),("ospray",OSPRayRenderer)):
    t=time.perf_counter()
    with busy():
        img=vp.render_image(size=(800,600), renderer=R(), background=(0,0,0))
    img.save(f"testdata/render_{name}.png")
    print(f"render {name}: {time.perf_counter()-t:.2f}s")
t=time.perf_counter()
with busy():
    vp.render_anim(filename="testdata/anim.gif", size=(320,240), fps=4,
                   renderer=OpenGLRenderer(), range=(0,2))
print(f"anim: {time.perf_counter()-t:.2f}s exists={os.path.exists('testdata/anim.gif')}")
w.session.export("testdata/exported.xyz","xyz"); print("export exists", os.path.exists("testdata/exported.xyz"))
w.session.save_session("testdata/saved.ovito"); print("session exists", os.path.exists("testdata/saved.ovito"))
w.console._exec("print('pipelines', len(pipelines)); print('count', data.particles.count)")
app.processEvents(); print("console done")
w.close(); app.quit()
