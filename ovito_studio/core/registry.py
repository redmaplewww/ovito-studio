"""Modifier catalogue: category, Chinese short description and search keywords.

Every class name here exists in the bundled, MIT-licensed ``ovito`` Python module.
Categories mirror the OVITO Pro command panel so the replica keeps the familiar
grouping instead of dumping 72 entries into one flat list.
"""
from __future__ import annotations

from typing import Dict, Tuple

CATEGORY_ORDER = [
    "结构识别",
    "力学与缺陷",
    "统计与关联",
    "表面与体",
    "选择与筛选",
    "变换与复制",
    "属性与着色",
    "轨迹处理",
    "数据操作",
    "脚本与自定义",
    "其他",
]

# name -> (category, 中文一句话说明)
MODIFIER_META: Dict[str, Tuple[str, str]] = {
    # ---------- 结构识别 ----------
    "CommonNeighborAnalysisModifier": ("结构识别", "共近邻分析（CNA），识别 FCC/HCP/BCC/二十面体局域结构"),
    "PolyhedralTemplateMatchingModifier": ("结构识别", "多面体模板匹配（PTM），对热噪声与应变更稳健的结构识别"),
    "IdentifyDiamondModifier": ("结构识别", "识别金刚石、立方金刚石与六方金刚石结构"),
    "IdentifyFCCPlanarFaultsModifier": ("结构识别", "识别 FCC 中的层错、孪晶界等面缺陷"),
    "ChillPlusModifier": ("结构识别", "CHILL+ 冰/水局域结构识别"),
    "AcklandJonesModifier": ("结构识别", "Ackland-Jones 键角分析，区分 FCC/HCP/BCC 局域环境"),
    "CentroSymmetryModifier": ("结构识别", "中心对称参数（CSP），度量局域反演对称性破坏"),
    "CoordinationPolyhedraModifier": ("结构识别", "构建配位多面体网格，用于可视化局域配位几何"),
    "VoronoiAnalysisModifier": ("结构识别", "Voronoi 剖分：配位数、面指数、体积与空洞分析"),
    "VoroTopModifier": ("结构识别", "VoroTop 局域拓扑类型分析（Voronoi 拓扑指纹）"),
    "WignerSeitzAnalysisModifier": ("结构识别", "Wigner-Seitz 胞分析：占据、空位与填隙缺陷"),
    "ClusterAnalysisModifier": ("结构识别", "按近邻连通性做团簇识别与统计"),
    "GrainSegmentationModifier": ("结构识别", "晶粒分割：按取向把多晶体系划分成晶粒"),
    "FindOverlappingParticlesModifier": ("结构识别", "查找距离过近/重叠的粒子对"),

    # ---------- 力学与缺陷 ----------
    "DislocationAnalysisModifier": ("力学与缺陷", "位错提取分析（DXA），输出位错线、Burgers 矢量与缺陷网格"),
    "AtomicStrainModifier": ("力学与缺陷", "原子级应变：以参考构型计算每个原子的应变张量"),
    "ElasticStrainModifier": ("力学与缺陷", "弹性应变：基于局域晶格变形的 Green-Lagrange 应变"),
    "BaderChargeIntegrationModifier": ("力学与缺陷", "Bader 电荷积分：从格点电荷密度分配给原子"),
    "BondOrderModifier": ("力学与缺陷", "键序参数，区分共价成键环境"),
    "FindRingsModifier": ("力学与缺陷", "环查找：统计非晶/玻璃网络中的环尺寸分布"),
    "BondAnalysisModifier": ("力学与缺陷", "键统计：按类型、长度、角度汇总成键信息"),
    "CalculateDisplacementsModifier": ("力学与缺陷", "计算相对参考帧的位移矢量与位移模长"),
    "DifferenceBetweenFramesModifier": ("力学与缺陷", "两帧之间的逐原子差异（属性变化）"),
    "CreateBondsModifier": ("力学与缺陷", "按距离/类型规则创建键拓扑"),

    # ---------- 统计与关联 ----------
    "CoordinationAnalysisModifier": ("统计与关联", "径向分布函数（RDF）与配位数积分"),
    "BondAngleDistributionModifier": ("统计与关联", "键角分布函数"),
    "BondLengthDistributionModifier": ("统计与关联", "键长分布函数"),
    "StructureFactorModifier": ("统计与关联", "结构因子 S(q)（静态结构因子）"),
    "SpatialCorrelationFunctionModifier": ("统计与关联", "空间关联函数（实空间两点相关）"),
    "SpatialBinningModifier": ("统计与关联", "空间分箱：把属性按网格做平均/求和/极值统计"),
    "HistogramModifier": ("统计与关联", "对任意属性做一维直方图"),
    "ScatterPlotModifier": ("统计与关联", "任意两个属性之间的散点图数据"),
    "TimeAveragingModifier": ("统计与关联", "沿轨迹对属性/格点/表格做时间平均"),
    "TimeSeriesModifier": ("统计与关联", "沿帧采样属性，生成时间序列表"),
    "ReducePropertyModifier": ("统计与关联", "按粒子类型归并属性，输出精简表"),

    # ---------- 表面与体 ----------
    "ConstructSurfaceModifier": ("表面与体", "构建表面网格（Alpha Shape / 高斯密度），可测孔洞与自由体积"),
    "CreateIsosurfaceModifier": ("表面与体", "从体数据/格点场提取等值面"),
    "RenderLAMMPSRegionsModifier": ("表面与体", "显示 LAMMPS region 定义的几何体"),

    # ---------- 选择与筛选 ----------
    "ExpressionSelectionModifier": ("选择与筛选", "用表达式选择粒子（支持属性、空间、类型条件）"),
    "SelectTypeModifier": ("选择与筛选", "按粒子类型选择"),
    "ManualSelectionModifier": ("选择与筛选", "手动选择：按索引或显式列表选择粒子"),
    "ExpandSelectionModifier": ("选择与筛选", "按近邻关系扩展当前选择（N 跳/截断半径）"),
    "InvertSelectionModifier": ("选择与筛选", "反选"),
    "ClearSelectionModifier": ("选择与筛选", "清空选择"),
    "DeleteSelectedModifier": ("选择与筛选", "删除选中粒子"),

    # ---------- 变换与复制 ----------
    "SliceModifier": ("变换与复制", "切片：按平面裁剪，或保留薄片区域"),
    "ReplicateModifier": ("变换与复制", "按周期方向复制晶胞"),
    "AffineTransformationModifier": ("变换与复制", "仿射变换：旋转/平移/缩放/剪切仿真盒与粒子"),
    "EditSimulationCellModifier": ("变换与复制", "编辑仿真盒矢量、周期性边界与原点"),
    "EditTypesModifier": ("变换与复制", "编辑粒子类型的名称、颜色、半径、质量等元数据"),
    "AssignColorModifier": ("变换与复制", "给粒子/键/网格等赋固定颜色"),

    # ---------- 属性与着色 ----------
    "TextLabelsModifier": ("属性与着色", "在场景中添加文字标签"),
    "AmbientOcclusionModifier": ("属性与着色", "环境光遮蔽（AO）屏幕空间效果"),
    "ColorByTypeModifier": ("属性与着色", "按粒子类型着色"),
    "ColorCodingModifier": ("属性与着色", "按属性数值做颜色映射（色标可调）"),
    "ComputePropertyModifier": ("属性与着色", "用表达式计算新属性（可含坐标、类型、邻居量）"),
    "FreezePropertyModifier": ("属性与着色", "冻结某帧的属性值，后续帧保持不变"),
    "AssignSharedVisualElementModifier": ("属性与着色", "让多个数据集共享同一可视化元素"),
    "RemovePropertyModifier": ("属性与着色", "删除指定属性列"),

    # ---------- 轨迹处理 ----------
    "LoadTrajectoryModifier": ("轨迹处理", "从另一个文件加载轨迹并合并到当前管线"),
    "SmoothTrajectoryModifier": ("轨迹处理", "对轨迹做时间平滑（滑动平均等）"),
    "UnwrapTrajectoriesModifier": ("轨迹处理", "展开跨周期边界的轨迹，消除坐标跳变"),
    "WrapPeriodicImagesModifier": ("轨迹处理", "把粒子坐标折回周期盒内"),
    "GenerateTrajectoryLinesModifier": ("轨迹处理", "生成粒子运动轨迹线，用于可视化"),

    # ---------- 数据操作 ----------
    "CombineDatasetsModifier": ("数据操作", "合并多个数据集（粒子/网格/表格）"),
    "CreateBondsModifier": ("数据操作", "按距离规则创建键"),
    "ReducePropertyModifier": ("数据操作", "按类型归并属性表"),

    # ---------- 脚本与自定义 ----------
    "PythonScriptModifier": ("脚本与自定义", "在管线中执行 Python 脚本，可读写任意数据（Pro 能力）"),
}

CATEGORY_KEYWORDS = {
    "结构识别": "structure cna ptm diamond voronoi coordination cluster grain",
    "力学与缺陷": "strain dislocation defect bader bond ring mechanics",
    "统计与关联": "rdf histogram scatter correlation structure factor time average series",
    "表面与体": "surface isosurface mesh pore cavity volume",
    "选择与筛选": "select expression filter delete expand invert",
    "变换与复制": "slice replicate affine cell transform types color",
    "属性与着色": "property color colormap compute freeze remove",
    "轨迹处理": "trajectory interpolate smooth unwrap wrap lines",
    "数据操作": "combine dataset bonds reduce",
    "脚本与自定义": "python script custom",
    "其他": "",
}