from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import pandas as pd
import streamlit as st


APP_TITLE = "Stata Empirical Assistant"


def stata_quote(path: str) -> str:
    """Return a Stata-friendly quoted Windows path."""
    return path.replace("\\", "/")


def sanitize_stata_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name).strip())
    if not cleaned:
        cleaned = "var"
    if cleaned[0].isdigit():
        cleaned = f"v_{cleaned}"
    return cleaned[:32]


def unique_names(names: Iterable[str]) -> list[str]:
    used: dict[str, int] = {}
    result: list[str] = []
    for name in names:
        base = sanitize_stata_name(name)
        candidate = base
        index = 1
        while candidate.lower() in used:
            suffix = f"_{index}"
            candidate = f"{base[: 32 - len(suffix)]}{suffix}"
            index += 1
        used[candidate.lower()] = 1
        result.append(candidate)
    return result


def read_uploaded_file(uploaded_file) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(uploaded_file)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(uploaded_file)
    raise ValueError("仅支持 .csv、.xlsx、.xls 文件。")


def build_import_command(command_path: str, source_file_name: str) -> str:
    suffix = Path(source_file_name).suffix.lower()
    safe_path = stata_quote(command_path)
    if suffix == ".csv":
        return f'import delimited using "{safe_path}", clear varnames(1) encoding(UTF-8)'
    return f'import excel using "{safe_path}", firstrow clear'


def build_regression_command(
    dep_var: str,
    core_vars: list[str],
    control_vars: list[str],
    year_var: str | None,
    industry_var: str | None,
    firm_id_var: str | None,
    use_year_fe: bool,
    use_industry_fe: bool,
    use_cluster: bool,
) -> tuple[str, str, str]:
    x_vars = core_vars + control_vars
    base_rhs = " ".join(x_vars)

    fe_terms: list[str] = []
    if use_year_fe and year_var:
        fe_terms.append(f"i.{year_var}")
    if use_industry_fe and industry_var:
        fe_terms.append(f"i.{industry_var}")

    cluster_var = firm_id_var or year_var or industry_var
    vce = f", vce(cluster {cluster_var})" if use_cluster and cluster_var else ", robust"

    reg_base = f"reg {dep_var} {base_rhs}{vce}"
    reg_fe_rhs = " ".join([base_rhs, *fe_terms]).strip()
    reg_fe = f"reg {dep_var} {reg_fe_rhs}{vce}" if fe_terms else reg_base
    return reg_base, reg_fe, vce


def build_do_file(
    original_file_name: str,
    stata_file_name: str,
    dep_var: str,
    core_vars: list[str],
    control_vars: list[str],
    year_var: str | None,
    industry_var: str | None,
    firm_id_var: str | None,
    use_year_fe: bool,
    use_industry_fe: bool,
    use_cluster: bool,
) -> str:
    all_x_vars = core_vars + control_vars
    corr_vars = " ".join([dep_var, *all_x_vars])
    reg_base, reg_fe, _ = build_regression_command(
        dep_var,
        core_vars,
        control_vars,
        year_var,
        industry_var,
        firm_id_var,
        use_year_fe,
        use_industry_fe,
        use_cluster,
    )

    notes = [
        "* 请将下面 local data_path 修改为你电脑中的真实数据文件路径",
        f'* 当前上传文件名: "{original_file_name}"',
    ]
    if use_cluster and not (firm_id_var or year_var or industry_var):
        notes.append("* 注意: 未选择可用于聚类的变量，因此回归命令默认使用 robust 标准误")

    lines = [
        "*" * 72,
        f"* {APP_TITLE}",
        "* Auto-generated Stata do-file",
        "*" * 72,
        "",
        "clear all",
        "set more off",
        "capture log close",
        "",
        *notes,
        f'local data_path "{stata_file_name}"',
        "",
        "* 1. 导入数据",
        build_import_command("`data_path'", original_file_name),
        "",
        "* 2. 基础数据检查",
        "describe",
        "summarize",
        "",
        "* 3. 相关系数矩阵",
        f"pwcorr {corr_vars}, sig star(0.1)",
        "",
        "* 4. 安装并加载结果导出工具",
        "capture which esttab",
        "if _rc ssc install estout, replace",
        "eststo clear",
        "",
        "* 5. 基准回归",
        reg_base,
        "eststo m1",
        "",
        "* 6. 加入固定效应后的回归",
        reg_fe,
        "eststo m2",
        "",
        "* 7. 导出回归结果",
        'esttab m1 m2 using "regression_results.rtf", replace '
        "b(%9.4f) se(%9.4f) star(* 0.10 ** 0.05 *** 0.01) "
        "stats(N r2_a, labels(\"Observations\" \"Adj. R-squared\")) "
        "title(\"Regression Results\")",
        "",
        "* 8. 可选: 保存日志",
        '* log using "stata_empirical_assistant.log", replace text',
        "",
    ]
    return "\n".join(lines)


def build_interpretation_template(
    dep_var: str,
    core_vars: list[str],
    control_vars: list[str],
    use_year_fe: bool,
    use_industry_fe: bool,
    use_cluster: bool,
    cluster_var: str | None,
) -> str:
    fe_text = []
    if use_year_fe:
        fe_text.append("年份固定效应")
    if use_industry_fe:
        fe_text.append("行业固定效应")
    fe_sentence = "，并控制了" + "和".join(fe_text) if fe_text else "，未加入固定效应"
    cluster_sentence = (
        f"标准误在 {cluster_var} 层面进行聚类调整"
        if use_cluster and cluster_var
        else "标准误采用稳健标准误调整"
    )
    controls = "、".join(control_vars) if control_vars else "未额外加入控制变量"
    core = "、".join(core_vars)

    return f"""本文以 {dep_var} 作为被解释变量，以 {core} 作为核心解释变量，控制变量包括 {controls}{fe_sentence}。回归结果显示，核心解释变量的回归系数为____，在____水平上显著，说明在控制其他因素后，{core} 与 {dep_var} 之间存在____关系。经济含义上，核心解释变量每增加一个单位，{dep_var} 平均变化____个单位。

在进一步加入固定效应后，核心解释变量的系数方向和显著性____，表明基准结果具有一定稳健性。本文回归中{cluster_sentence}，以缓解异方差或组内相关可能带来的统计推断偏误。总体来看，实证结果支持/不支持本文提出的研究假设。"""


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="📊", layout="wide")
    st.title(APP_TITLE)
    st.caption("为金融、会计、经济学研究生生成可运行的 Stata 实证分析 do-file。")

    uploaded_file = st.file_uploader("上传 Excel 或 CSV 数据文件", type=["xlsx", "xls", "csv"])

    if uploaded_file is None:
        st.info("请先上传一个 .xlsx、.xls 或 .csv 文件。")
        return

    try:
        df = read_uploaded_file(uploaded_file)
    except Exception as exc:
        st.error(f"读取文件失败: {exc}")
        return

    if df.empty:
        st.warning("文件已读取，但数据为空。")
        return

    original_columns = [str(column) for column in df.columns]
    stata_columns = unique_names(original_columns)
    rename_map = dict(zip(original_columns, stata_columns))
    display_df = df.copy()
    display_df.columns = stata_columns

    st.success(f"已读取 {uploaded_file.name}: {df.shape[0]} 行，{df.shape[1]} 列。")

    if original_columns != stata_columns:
        with st.expander("变量名已自动转换为 Stata 兼容格式"):
            st.dataframe(
                pd.DataFrame({"原始变量名": original_columns, "Stata变量名": stata_columns}),
                use_container_width=True,
            )

    with st.expander("数据预览", expanded=True):
        st.dataframe(display_df.head(20), use_container_width=True)

    st.subheader("模型设定")
    col1, col2 = st.columns(2)

    with col1:
        dep_var = st.selectbox("因变量", stata_columns)
        core_vars = st.multiselect(
            "核心自变量",
            [col for col in stata_columns if col != dep_var],
        )
        control_vars = st.multiselect(
            "控制变量",
            [col for col in stata_columns if col not in [dep_var, *core_vars]],
        )

    with col2:
        optional_vars = ["不选择"] + stata_columns
        year_var = st.selectbox("年份变量", optional_vars)
        industry_var = st.selectbox("行业变量", optional_vars)
        firm_id_var = st.selectbox("公司ID变量", optional_vars)
        use_year_fe = st.checkbox("加入年份固定效应", value=True)
        use_industry_fe = st.checkbox("加入行业固定效应", value=False)
        use_cluster = st.checkbox("使用聚类标准误", value=True)

    year_var = None if year_var == "不选择" else year_var
    industry_var = None if industry_var == "不选择" else industry_var
    firm_id_var = None if firm_id_var == "不选择" else firm_id_var

    can_generate = bool(dep_var and core_vars)
    if not can_generate:
        st.warning("请选择至少一个核心自变量后生成 do-file。")
        return

    suggested_path = f"C:/path/to/your/data/{uploaded_file.name}"
    stata_file_path = st.text_input(
        "Stata 中的数据文件路径",
        value=suggested_path,
        help="Windows 用户可复制资源管理器路径，例如 C:/Users/YourName/Desktop/data.xlsx。",
    )

    do_file = build_do_file(
        uploaded_file.name,
        stata_file_path,
        dep_var,
        core_vars,
        control_vars,
        year_var,
        industry_var,
        firm_id_var,
        use_year_fe,
        use_industry_fe,
        use_cluster,
    )

    cluster_var = firm_id_var or year_var or industry_var
    interpretation = build_interpretation_template(
        dep_var,
        core_vars,
        control_vars,
        use_year_fe,
        use_industry_fe,
        use_cluster,
        cluster_var,
    )

    st.subheader("生成的 Stata do-file")
    st.code(do_file, language="stata")
    st.download_button(
        "下载 .do 文件",
        data=do_file.encode("utf-8"),
        file_name="stata_empirical_assistant.do",
        mime="text/plain",
    )

    st.subheader("中文论文式结果解读模板")
    st.text_area("可复制到论文初稿中继续修改", value=interpretation, height=220)
    st.download_button(
        "下载结果解读模板",
        data=interpretation.encode("utf-8"),
        file_name="result_interpretation_template.txt",
        mime="text/plain",
    )


if __name__ == "__main__":
    main()
