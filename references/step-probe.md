# 离线核对 STEP 包络

对可信的本地 STEP 或 STP，使用已安装 CadQuery 和 OCP 后端的 Python 运行。不会启动 AD、写入源库或改动 STEP。只查 [SQLite 库内模型](library-db.md) 原始包络时也可使用 library_db.py measure。以下是随包虚构样例，目标数值仅用于复现实验。

```sh
python scripts/step_probe.py assets/models/example/DEMO_R.step --rotation 0 0 90 --order XYZ --offset 1 2 0.1 --target 0.85 1.65 0.1 0.65 --tol 0.001
```

- 将目标与源模型统一到毫米、同一安装面和同一局部坐标系。以安装面 Z=0、朝器件外侧为正，穿板引脚可使 MinZ 为负。底面先换算到器件侧的右手坐标，避免重复镜像。
- rotation 的三个数始终对应绕 X、Y、Z 的右手正角度，单位度。order 指定实际操作顺序，如 ZXY 为先 Z 再 X 再 Y。绕过原点的固定坐标轴旋转整个几何体，最后按 offset 加上 X/Y/Z 平移。原点不同、模型含预旋转或安装偏置时先换算。AD 的属性和插件角度定义需要独立核实，不能直接假定相同。用原点、1 脚和非对称特征校验。
- target 依次填写期望 X 总尺寸、Y 总尺寸、最低 Z 和最高 Z，tol 为四项共同的允许绝对偏差，全部使用 mm。对照独立手册或受控图纸选取。输出 raw_bbox_mm、placed_bbox_mm 的六项为最小 X/Y/Z 和最大 X/Y/Z。原始包络和变换后包络分别在真实几何上测量，包含导入的全部根对象。样例绕 Z 旋转 90° 后长宽互换，抬高 0.1 mm 后 Z 范围为 0.10 到 0.65 mm。
- 退出 0 表示四项在给定偏差内，1 表示超差，2 表示输入、依赖或读取问题。没有可用 CAD 后端时保留待核。XY 位置偏差需另对照实际边界坐标。对称外形可能旋转错误仍通过，极性和首脚按[方向验收](orientation.md)复核。这个检查不能证明机械干涉、装配公差或模型语义无误。
