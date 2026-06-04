# Stata Empirical Assistant

一个面向金融、会计、经济学研究生的 Streamlit 小工具。用户上传 Excel/CSV 数据后，可以选择因变量、核心自变量、控制变量、年份变量、行业变量、公司 ID 变量、固定效应和聚类标准误设置，自动生成可运行的 Stata `.do` 文件，并附带中文论文式结果解读模板。

## 功能

- 上传 `.xlsx`、`.xls`、`.csv` 数据文件
- 自动读取并展示变量名
- 自动将不符合 Stata 规范的变量名转换为兼容格式
- 选择因变量、核心自变量、控制变量
- 选择年份变量、行业变量、公司 ID 变量
- 设置年份固定效应、行业固定效应
- 设置聚类标准误
- 自动生成包含以下步骤的 Stata do-file:
  - 清理环境
  - 导入数据
  - `describe`
  - `summarize`
  - `pwcorr`
  - 基准回归
  - 加入固定效应回归
  - 聚类稳健标准误
  - `esttab` 导出结果
- 页面显示 do-file 代码
- 下载 `.do` 文件
- 生成中文论文式结果解读模板

## Windows 运行方法

### 1. 安装 Python

建议安装 Python 3.10 或更高版本。安装时请勾选:

```text
Add Python to PATH
```

安装后在 PowerShell 中检查:

```powershell
python --version
```

### 2. 创建虚拟环境

在项目目录中打开 PowerShell:

```powershell
python -m venv .venv
```

激活虚拟环境:

```powershell
.\.venv\Scripts\Activate.ps1
```

如果 PowerShell 提示脚本执行被禁止，可以运行:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

然后重新激活虚拟环境。

### 3. 安装依赖

```powershell
pip install -r requirements.txt
```

### 4. 启动项目

```powershell
streamlit run app.py
```

浏览器会自动打开页面。如果没有自动打开，可以访问终端中显示的本地地址，通常是:

```text
http://localhost:8501
```

## 使用说明

1. 上传 Excel 或 CSV 数据。
2. 检查数据预览和变量名。
3. 选择因变量、核心自变量和控制变量。
4. 选择年份变量、行业变量和公司 ID 变量。
5. 勾选是否加入年份固定效应、行业固定效应、聚类标准误。
6. 修改 Stata 中的数据文件路径。
7. 复制页面中的 do-file 代码，或点击按钮下载 `.do` 文件。
8. 在 Stata 中打开并运行生成的 `.do` 文件。

## 注意事项

- Stata 对变量名有长度和字符限制。本工具会将空格、中文、特殊符号等转换为下划线形式，并保证变量名不超过 32 个字符。
- 如果上传的文件中含有中文变量名，建议在正式实证分析前手动检查转换后的变量名是否清晰。
- 生成的 do-file 中，数据路径需要改成你电脑上的真实路径。
- `esttab` 来自 Stata 的 `estout` 包。生成的 do-file 会自动检查并安装:

```stata
capture which esttab
if _rc ssc install estout, replace
```

## 项目结构

```text
Stata Empirical Assistant/
├── app.py
├── requirements.txt
└── README.md
```

## 后续可扩展方向

- 支持描述性统计表导出
- 支持 winsorize 缩尾处理
- 支持变量取对数和标准化
- 支持 `reghdfe`
- 支持 DID、PSM、IV、Logit/Probit 模型模板
- 支持根据回归结果自动生成更完整的论文表格说明
