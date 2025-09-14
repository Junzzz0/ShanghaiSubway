## 上海地铁换乘系统（PyQt5）

### 环境
- Windows 11，Python 3.9+
- 依赖：见 `requirements.txt`（PyQt5）

安装依赖：
```powershell
pip install -r requirements.txt
```

### 运行
```powershell
python main.py
```

### 主要功能
- 路线查询：支持“时间最短 / 换乘最少”两种模式，输出分段换乘说明与总耗时/换乘数。
- 动态显示：逐段高亮路径并以红点标记当前站，支持“动态显示/暂停/重置”。动画进行时会暂禁“查询线路”。
- 线路图渲染：按线路颜色绘制轨道与站点，自动避让标签遮挡。
- 站点工具：查询站点坐标；新增站点或新建线路（支持选色），同名站自动识别为换乘站。

### 基本操作
1. 输入“起点/终点”，选择“模式”，点击“查询线路”。
2. 点击“动态显示”播放路线动画；可暂停/重置。
3. 在“站名”框输入后点“查询坐标”；或点“添加站点/线路”进行扩展。

### 打包为 exe（PyInstaller）
在你的虚拟环境中执行：
```powershell
pyinstaller -F -w --name "ShanghaiSubway" --collect-all PyQt5 main.py
```
生成文件位于 `dist/ShanghaiSubway.exe`。如需图标：添加 `--icon app.ico`。

### 说明
- 数据来源：`data.py` 的 `LINES/LINE_COLORS`；算法与结构在 `subway_model.py`。
- 程序启动默认最大化窗口。
- 站名需与数据一致；输入为空或不可达会提示。
