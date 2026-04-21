#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from string import Formatter

from profile_definitions import PROFILE_CONFIG


MANUAL_PLACEHOLDERS = {
    "committee_session": "【待补充：会议次序】",
    "minutes_no": "【待补充：会议纪要编号】",
    "issue_date": "【待补充：签发日期】",
    "portfolio_cutoff_date": "【待补充：组合投放截止日期】",
    "portfolio_amount": "【待补充：组合投放金额】",
    "portfolio_weighted_tax_xirr": "【待补充：组合加权税后XIRR】",
    "reference_or_challenge_rate": "【待补充：参考收益率】",
    "pricing_policy_year": "【待补充：定价方案年份】",
}


def load_json(path: Path) -> dict:
    loaded = json.loads(path.read_text())
    if not isinstance(loaded, dict):
        raise ValueError("Input JSON must be an object.")
    return loaded


def extract_numeric(amount_text: str) -> float:
    match = re.search(r"([\d,]+(?:\.\d+)?)", amount_text)
    if not match:
        raise ValueError(f"Unable to parse amount from: {amount_text}")
    return float(match.group(1).replace(",", ""))


def compact_wan(amount_text: str) -> str:
    amount = extract_numeric(amount_text)
    if abs(amount - round(amount)) < 1e-8:
        return f"{int(round(amount))}万元"
    rendered = f"{amount:.2f}".rstrip("0").rstrip(".")
    return f"{rendered}万元"


def wan_to_yi(amount_text: str, digits: int = 2) -> str:
    amount_wan = extract_numeric(amount_text)
    amount_yi = amount_wan / 10000
    return f"{amount_yi:.{digits}f}亿元"


def strip_funds_use_prefix(text: str) -> str:
    stripped = re.sub(r"^用于支付", "", text).strip()
    return stripped.rstrip("。.")


def strip_item_prefix(text: str) -> str:
    cleaned = re.sub(r"^(?:\d+[、.]|（\d+）)\s*", "", text.strip())
    return cleaned.rstrip("。.;；")


def render_numbered_items(items: list[str]) -> str:
    normalized = [strip_item_prefix(item) for item in items if strip_item_prefix(item)]
    if not normalized:
        return ""
    if len(normalized) == 1:
        return normalized[0] + "。"
    rendered = []
    for index, item in enumerate(normalized, start=1):
        suffix = "。" if index == len(normalized) else "；"
        rendered.append(f"（{index}）{item}{suffix}")
    return "".join(rendered)


def render_inline_summary(items: list[str], prefix: str) -> str:
    rendered = render_numbered_items(items)
    if not rendered:
        return ""
    return prefix + rendered


def compact_sentence(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().rstrip("。")


def normalized_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def first_match(text: str, *patterns: str) -> str:
    source = normalized_text(text)
    for pattern in patterns:
        match = re.search(pattern, source)
        if match:
            return match.group(1).strip()
    return ""


def join_clauses(clauses: list[str], delimiter: str = "，") -> str:
    cleaned = [compact_sentence(clause) for clause in clauses if compact_sentence(clause)]
    return delimiter.join(cleaned)


def clean_counterparty_heading(text: str) -> str:
    heading = normalized_text(text)
    if not heading:
        return ""
    heading = heading.replace("控股股东", "")
    heading = heading.replace("实控人", "")
    heading = heading.replace("提供连带责任担保", "")
    heading = heading.replace("  ", " ")
    return heading.strip("，。、； ")


def summarize_storage_lessee(summary: str) -> str:
    source = normalized_text(summary)
    if not source:
        return ""

    established = first_match(source, r"成立于([^，。]+)")
    capital = first_match(source, r"注册资本([^，。]+)")
    shareholder = first_match(source, r"由([^。]+?持股100%)")
    business_status = first_match(source, r"工商公示信息查询显示([^。]+)")

    opening = join_clauses(
        [
            f"承租人成立于{established}" if established else "",
            f"注册资本{capital}" if capital else "",
            f"由{shareholder}" if shareholder else "",
        ]
    )
    compliance_points = []
    if business_status:
        compliance_points.append(f"工商公示状态{business_status}")
    if "无登记情况" in source or "未见登记" in source:
        compliance_points.append("中登网未见登记")
    if "无历史贷款记录" in source and "征信良好" in source:
        compliance_points.append("人行征信无历史贷款记录，征信良好")
    elif "征信良好" in source:
        compliance_points.append("人行征信良好")
    if "无负面舆情" in source:
        compliance_points.append("未见重大涉诉、负面舆情等异常信息")

    sentences = []
    if opening:
        sentences.append(opening + "。")
    if compliance_points:
        sentences.append(join_clauses(compliance_points) + "。")
    return "".join(sentences)


def summarize_storage_epc(summary: str) -> str:
    source = normalized_text(summary)
    if not source:
        return ""

    established = first_match(source, r"成立于([^，。]+)")
    legal_rep = first_match(source, r"法人([^，。]+)")
    qualifications = []
    if "电力工程施工总承包二级" in source:
        qualifications.append("电力工程施工总承包二级")
    if "承装（承修、承试）类三级" in source or "承装、承修、承试类三级" in source:
        qualifications.append("承装（承修、承试）类三级")
    storage_perf = first_match(
        source,
        r"工商业储能：历史业绩合计([\d.]+MW/[\d.]+MWh)",
        r"工商业储能项目（([\d.]+MW/[\d.]+MWh)）",
    )
    pv_perf = first_match(
        source,
        r"光伏：历史业绩([\d.]+MWp)",
        r"光伏电站项目（([\d.]+MWp)）",
    )
    cooperation = first_match(source, r"合作情况：([^。]+)")

    opening = join_clauses(
        [
            f"EPC方成立于{established}" if established else "",
            f"法人为{legal_rep}" if legal_rep else "",
            f"具备{'及'.join(qualifications)}资质" if qualifications else "",
        ]
    )
    performance = join_clauses(
        [
            f"已完成工商业储能项目合计{storage_perf}" if storage_perf else "",
            f"光伏项目{pv_perf}" if pv_perf else "",
            "具备储能及光伏项目建设经验，可保障本项目顺利完工并网" if storage_perf or pv_perf else "",
        ]
    )

    sentences = []
    if opening:
        sentences.append(opening + "。")
    if performance:
        sentences.append(performance + "。")
    if cooperation:
        sentences.append(f"与我司{compact_sentence(cooperation)}。")
    return "".join(sentences)


def summarize_storage_use_side(summary: str) -> str:
    source = normalized_text(summary)
    if not source:
        return ""

    established = first_match(source, r"成立于([^，。]+)")
    capital = first_match(source, r"注册资本([^，。]+)")
    business = first_match(
        source,
        r"专注于([^。]+?销售)",
        r"主营业务主要包括([^。]+)",
    )
    certs = []
    if "国家级高新技术企业" in source:
        certs.append("国家级高新技术企业")
    if "专精特新“小巨人”" in source:
        certs.append("专精特新“小巨人”企业")
    elif "专精特新" in source:
        certs.append("专精特新企业")
    customer_base = "下游客户包括中车等轨道交通客户及高性能风力发电机制造商" if "中车" in source else ""

    annual_power = first_match(source, r"总用电为(\d+万kwh)", r"总用电约(\d+万kWh)")
    peak_power = first_match(source, r"尖峰用电(\d+万kwh)")
    normal_peak_power = first_match(source, r"峰段用电(\d+万Kwh)", r"峰段用电(\d+万kwh)")
    load_pattern = first_match(source, r"呈“([^”]+)”特征")
    annual_power = annual_power.replace("kwh", "kWh")
    peak_power = peak_power.replace("kwh", "kWh")
    normal_peak_power = normal_peak_power.replace("Kwh", "kWh").replace("kwh", "kWh")

    profile_points = [
        f"用电/业主方成立于{established}" if established else "",
        f"注册资本{capital}" if capital else "",
        "已足额实缴" if "已足额实缴" in source else "",
        f"主要从事{business}" if business else "",
        f"为{'、'.join(certs)}" if certs else "",
        customer_base,
    ]
    load_points = [
        f"最近一年总用电约{annual_power}" if annual_power else "",
        f"其中尖峰/峰段用电约{peak_power}/{normal_peak_power}" if peak_power and normal_peak_power else "",
        "企业24小时生产" if "24小时工作" in source else "",
        f"负荷呈“{load_pattern}”特征" if load_pattern else "",
        "光伏发电时段仍有明显负荷，具备较好的储能消纳基础" if "光伏发电时段仍有明显负荷" in source else "",
    ]
    risk_points = []
    if "已撤诉" in source and ("近年不涉及重大涉诉情况" in source or "媒体负面披露情况：无" in source):
        risk_points.append("历史涉诉主要为2019年金融借款合同纠纷且已撤诉")
    if "近年不涉及重大涉诉情况" in source:
        risk_points.append("近年未见重大涉诉")
    if "媒体负面披露情况：无" in source:
        risk_points.append("未见媒体负面披露")

    sentences = []
    first_sentence = join_clauses(profile_points)
    second_sentence = join_clauses(load_points)
    third_sentence = join_clauses(risk_points)
    if first_sentence:
        sentences.append(first_sentence + "。")
    if second_sentence:
        sentences.append(second_sentence + "。")
    if third_sentence:
        sentences.append(third_sentence + "。")
    return "".join(sentences)


def summarize_storage_guarantor(summary: str) -> str:
    source = normalized_text(summary)
    if not source:
        return ""

    guarantor_company = first_match(source, r"担保人([^为]+?)为承租人的全资母公司")
    established = first_match(source, r"成立于([^，。]+)")
    controller = first_match(source, r"实控人为([^。]+)")
    spouse = "唐杨竹" if "唐杨竹" in source else "其配偶"
    total_properties = first_match(source, r"房产合计约([\d.]+万)")
    total_assets = first_match(source, r"则合计约([\d.]+万)")
    total_loans = first_match(source, r"负债余额总计为([\d.]+万元?)")

    company_sentence = join_clauses(
        [
            f"担保方为承租人控股股东{guarantor_company}及实控人{controller}、{spouse}夫妇" if guarantor_company and controller else "",
            f"其中母公司成立于{established}" if established else "",
            "为承租人全资母公司" if guarantor_company else "",
        ]
    )
    credit_points = []
    if "无存量贷款" in source and "征信良好" in source:
        credit_points.append("母公司人行征信无存量贷款，征信良好")
    elif "征信良好" in source:
        credit_points.append("母公司征信良好")
    if total_properties:
        asset_clause = f"实控人夫妇名下房产合计约{total_properties}元"
        if total_assets:
            asset_clause += f"，若叠加所持新能源投资平台净资产，相关资产合计约{total_assets}元"
        credit_points.append(asset_clause)
    if total_loans:
        credit_points.append(f"两人贷款余额合计{total_loans}")
    if "无逾期记录" in source:
        credit_points.append("未见逾期记录")
    if "不涉及法律诉讼情况" in source or "不涉及法律诉讼" in source:
        credit_points.append("未见诉讼异常")
    if "无负面舆情和行政处罚记录" in source:
        credit_points.append("未见行政处罚及负面舆情")

    closing = ""
    if "光储充领域投资经验丰富" in source or "光储充领域投资经验" in source:
        closing = "结合其实控人在光储充领域的投资经验，可为本项目提供较好的增信支持。"

    sentences = []
    if company_sentence:
        sentences.append(company_sentence + "。")
    if credit_points:
        sentences.append(join_clauses(credit_points, delimiter="；") + "。")
    if closing:
        sentences.append(closing)
    return "".join(sentences)


def build_storage_counterparties_block(data: dict) -> str:
    counterparties = data.get("counterparties", {})
    sections = [
        ("承租人", data.get("lessee"), summarize_storage_lessee(counterparties.get("lessee_summary", ""))),
        ("EPC", data.get("epc"), summarize_storage_epc(counterparties.get("epc_summary", ""))),
        ("用电/业主方", data.get("use_side"), summarize_storage_use_side(counterparties.get("use_side_summary", ""))),
        (
            "担保方",
            clean_counterparty_heading(data.get("guarantor", "")) or data.get("guarantor"),
            summarize_storage_guarantor(counterparties.get("guarantor_summary", "")),
        ),
    ]

    rendered_sections = []
    index = 1
    for label, heading, body in sections:
        if not heading and not body:
            continue
        block = f"{index}、{label}——{heading or body}。"
        if body:
            block += f"\n         {body}"
        rendered_sections.append(block)
        index += 1
    return "\n\n         ".join(rendered_sections)


def build_storage_rationale(data: dict) -> str:
    rationale_parts = []
    guarantee_clause = render_inline_summary(data.get("guarantee_measures", []), "本项目增信措施主要包括")
    if guarantee_clause:
        rationale_parts.append(guarantee_clause)

    counterparties = data.get("counterparties", {})
    use_side_summary = normalized_text(counterparties.get("use_side_summary", ""))
    epc_summary = normalized_text(counterparties.get("epc_summary", ""))
    support_points = []
    if "总用电为" in use_side_summary and "24小时工作" in use_side_summary:
        total_power = first_match(use_side_summary, r"总用电为(\d+万kwh)", r"总用电约(\d+万kWh)")
        if total_power:
            total_power = total_power.replace("kwh", "kWh")
            support_points.append(f"业主方最近一年总用电约{total_power}，且企业24小时生产，储能消纳基础较好")
    if "国家级高新技术企业" in use_side_summary or "专精特新“小巨人”" in use_side_summary:
        support_points.append("业主方经营资质和产业地位较好，生产经营具有一定稳定性")
    if "电力工程施工总承包二级" in epc_summary:
        support_points.append("EPC具备相应建设资质和项目经验，可保障项目顺利建设并网")
    if "光储充领域投资经验" in normalized_text(counterparties.get("guarantor_summary", "")):
        support_points.append("投资人及担保方在光储充领域具备一定投资经验，担保结构较为完整")
    if support_points:
        rationale_parts.append(join_clauses(support_points, delimiter="；") + "。")

    conclusion = compact_sentence(data.get("conclusion", ""))
    if conclusion:
        rationale_parts.append(conclusion + "。")
    return "".join(rationale_parts)


def build_runtime_context(data: dict) -> dict:
    supplemental = dict(data.get("supplemental_fields", {}))
    supplemental.setdefault("addressee", "王总")
    missing_fields = data.get("missing_fields", [])
    for item in missing_fields:
        if item.get("source") != "user":
            continue
        name = item.get("name")
        if name and name not in supplemental:
            supplemental[name] = MANUAL_PLACEHOLDERS.get(name, f"【待补充：{name}】")
    return supplemental


def ensure_output_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def placeholder_names(template_text: str) -> list[str]:
    names = []
    for _, field_name, _, _ in Formatter().parse(template_text):
        if field_name:
            names.append(field_name)
    return names


def render_template(template_path: Path, context: dict) -> str:
    template_text = template_path.read_text()
    missing = []
    for name in placeholder_names(template_text):
        value = context.get(name)
        if value is None:
            missing.append(name)
        elif isinstance(value, str) and not value.strip():
            missing.append(name)
    if missing:
        raise ValueError(f"Template placeholders missing values: {', '.join(sorted(set(missing)))}")
    return template_text.format(**context)


def default_display_values(data: dict) -> tuple[str, str, str]:
    supplemental = data.get("supplemental_fields", {})
    project_name = supplemental.get("project_name_override") or data.get("project_name", "")
    project_name_bracket = supplemental.get("project_name_bracket_override") or data.get(
        "project_name_bracket",
        project_name,
    )
    tax_xirr_display = supplemental.get("tax_xirr_override") or data.get("tax_xirr", "")
    return project_name, project_name_bracket, tax_xirr_display


def build_guiyang_blocks(data: dict, project_name_full: str, tax_xirr_display: str) -> dict:
    funds_use = strip_funds_use_prefix(data["funds_use"])
    project_amount_short = compact_wan(data["lease_amount"]).replace("万元", "万")
    return {
        "transaction_structure_paragraph": (
            f"{project_name_full}，承租人为{data['lessee']}，EPC为{data['epc']}，屋顶产权方及实际用电方为"
            f"{data['use_side']}，租赁物为光伏电站设备，交易金额不超过{data['lease_amount_formal']}，租赁期限"
            f"{data['lease_term']}，租金年利率为{data['annual_rate']}。租金支付方式为按季度指定本金还款，预付租金"
            f"{data['prepayment_ratio']}，即{data['prepayment_formal']}，资产余值1.00万元，税后XIRR不低于{tax_xirr_display}。"
        ),
        "project_specifics_paragraph": (
            f"本项目属于光伏产业类直租项目，项目金额{project_amount_short}，租赁期限"
            f"{data['lease_term']}，资金用于支付{funds_use}。本项目亮点在于：（1）屋顶方为贵阳轨道交通三号线建设运营有限公司，"
            "该公司为贵阳市政府出资代表贵阳市城市轨道交通集团有限公司和中国中铁联合体成立、负责运营贵阳市轨道交通3号线一期工程PPP项目的公司。"
            "2025年，东风车辆段、洛湾站全年白天用电量预估为2558万kWh、2070万kwh，保守测算白天发电量对本项目光伏电站首年发电量覆盖率约685%、831%，消纳有保障；"
            "（2）电价较高，根据承租人与屋顶方签署的EMC合同，双方按实际电价×【95%】进行结算，电费结算价测算约0.6146元/kwh，电价较高，项目经济性好；"
            "（3）实控人赵敏及其配偶杨海深耕光伏领域多年，杨海为贵州省晟晟建设工程有限公司总经理、法人，该公司新能源施工经验包括贵州华电织金县洪家渡水光互补 300MW光伏项目场区土建及安装工程(Ⅳ)标”“晶泽新能源镇雄有限公司10mwp分布式光电站项目”“中广核都匀市青阳200MW风光互补农业光伏电站项目集电线路建筑及安装I标”等。"
            "此外，杨海于2021-2023年与国电投山东能源发展有限公司共同成立贵州国电投铭瑞达新能源有限公司，成功推动威宁县、纳雍县、赫章县多个光伏项目的前期筹备开发，光伏投资经验、资源丰富。"
        ),
        "counterparties_block": (
            f"1、承租人——{data['lessee']}。\n"
            "         承租人为新成立的项目公司，暂无实质经营，征信无逾期、不良等负面记录。\n\n"
            f"         2、EPC——{data['epc']}。\n"
            "         EPC方北京尚方智慧清洁能源有限公司，成立于2022年2月，原名中顺同昌（北京）科技有限公司，于2023年5月被珠海尚方收购，并更至现名。该公司具有建筑业企业资质证书、电力工程施工总承包贰级、机电工程施工总承包贰级，该资质满足国内户用及工商业分布式光伏电站开发建设需要。珠海尚方为股权平台，未实际开展业务，主要由北京尚方从事分布式光伏电站的开发、踏勘、设计、建设、运营等业务。尚方为我司兄弟公司，与我司历史合作充分，能够保障项目按期推进施工进度并顺利并网。\n\n"
            f"         3、用电方——{data['use_side']}。\n"
            "         项目屋顶方及用电方贵阳轨道交通三号线建设运营有限公司成立于2019年01月23日，位于贵阳市观山湖区龙滩坝路迈德国际A2栋17-19层，注册资金20亿元，法人费富华，统一社会信用代码为91520115MA6HJ44X3L，所属行业为道路运输业。根据《贵阳市轨道交通3号线一期工程PPP项目特许经营协议》，其签订双方为贵阳市交通委员会及贵阳轨道交通三号线一期工程建设管理有限公司（即屋顶方，曾用名），屋顶方为贵阳市政府出资代表贵阳市城市轨道交通集团有限公司和中国中铁联合体成立、负责运营贵阳市轨道交通3号线一期工程PPP项目的公司。2025年，东风车辆段、洛湾站全年白天用电量预估为2558万kWh、2070万kwh，保守测算白天发电量对本项目光伏电站首年发电量覆盖率约685%、831%，消纳有保障。\n\n"
            "         4、担保人1——贵州省晟晟建设工程有限公司。\n"
            "          贵州省晟晟建设工程有限公司成立于2014年10月22日，注册资金4900万元，已足额实缴，公司法人及实控人为杨海（担保人3）。贵州晟晟是一家综合性施工企业，具备如下资质：建筑工程施工总承包贰级、公路工程施工总承包贰级、水利水电工程施工总承包贰级、电力工程施工总承包贰级、市政公用工程施工总承包贰级、电子与智能化工程专业承包贰级、消防设施工程专业承包贰级、建筑装修装饰工程专业承包贰级、城市及道路照明工程专业承包贰级、环保工程专业承包贰级。历史业绩方面，贵州晟晟承接了省内多个地市（州）房屋建筑、电力、市政，景观绿化、景观道路及附属工程、土地整治项目等工程，近1年中标政府项目28次。截至2025年9月，担保人总资产为1.03亿元（含货币资金518.52万）。担保人1同为本项目分包方。\n\n"
            "         5、担保人2——赵敏。\n"
            "         赵敏为承租人实控人及担保人杨海之配偶。赵敏征信良好，名下存量负债仅有信用卡余额10.3万元，其名下独立所有房产1套，价值约188.51万元。\n\n"
            "         6、担保人3——杨海。\n"
            "         杨海为担保人1贵州晟晟的法人及担保人赵敏之配偶。杨海征信良好，名下有存量贷款166.23万元，其与配偶赵敏名下共同拥有贵阳北站北大资源梦想城A08号楼1单元房产12套，建筑面积合计509.74㎡，价值约356.82万元。此外，担保人在新能源、建设工程领域经验丰富，曾与国电投山东合作成立项目公司以开发新能源项目，名下有建设工程公司“贵州省晟晟建设工程有限公司”（担保人1），政府项目资源丰富。具体履历如下： （1）2014.10.21-至今，贵州省晟晟建设工程有限公司总经理、法人，历史业绩包括“贵州华电织金县洪家渡水光互补 300MW光伏项目场区土建及安装工程(Ⅳ)标”“晶泽新能源镇雄有限公司10MW分布式光伏电站项目”“中广核都匀市青阳200MW风光互补农业光伏电站项目集电线路建筑及安装I标”等。 （2）2021.08.10-2023.02.10，贵州国电投铭瑞达新能源有限公司副总经理。该公司系与国电投山东能源发展有限公司合作成立，任职期间成功推动威宁县、纳雍县、赫章县多个光伏项目的前期筹备开发。"
        ),
        "rationale_paragraph": (
            "本项目用电方优质，为贵阳市地铁3号线实际运营方，东风车辆段、洛湾站段的用电方消纳覆盖率分别约为685%、831%，消纳有保障。同时，本项目约定节能电价比例极高，承租人与用电方按实际电价的【95%】进行结算，项目收益性优秀，项目收益能够覆盖各期应偿还我司租金。本项目担保结构较为扎实，拉入实控人夫妇及其名下施工建设单位，担保人名下房产较多、收入来源渠道广泛，能够为本项目提供担保。同时，投资人在光伏电站领域的投资和施工经验丰富，曾参与多个大型光伏电站建设工程、与山东国电投合作开发西南区域项目，其深厚的光伏电站领域投资背景有助于本项目电站的建成、并网及后续运营。"
        ),
    }


def build_huilai_blocks(data: dict, project_name_full: str, tax_xirr_display: str) -> dict:
    lease_amount_yi = data["lease_amount"]
    prepayment_display = data["prepayment"]
    funds_use = strip_funds_use_prefix(data["funds_use"])
    return {
        "transaction_structure_paragraph": (
            f"{project_name_full}，承租人为{data['lessee']}，EPC为{data['epc']}，租赁物为{data['lease_asset']}，"
            f"交易金额不超过{lease_amount_yi}，租赁期限{data['lease_term']}，租金年利率为{data['annual_rate']}。租金支付方式为按季度指定本金还款，"
            f"预付租金{data['prepayment_ratio']}，即{prepayment_display}，资产余值1.00万元，税后XIRR不低于{tax_xirr_display}。"
        ),
        "project_specifics_paragraph": (
            f"本项目属于电网侧独立储能产业类直租项目，项目金额{lease_amount_yi}，租赁期限{data['lease_term']}，资金用于用于支付{funds_use}。"
            "本项目亮点在于：\n（1）资产稀缺性：本项目接入220kV陂美站最后一个备用间隔，本项目占用后，后续竞争对手在该区域将面临无间隔可用的技术壁垒，形成了极强的物理排他性；"
            "（2）本项目接入220kV陂美站线路长度仅约0.5km，配套工程投资成本较备选方案低84%，大幅降低了初始 CAPEX 和后续线损成本。同时，极短的接入距离有助于提升本储能电站对电网AGC调频指令的响应速度，利好电网对本项目调频调用的优先级，支撑本项目的调频中标量和调频出清收入，保障第一还款来源；"
            "（3）目前已建成的7个项目均位于珠三角、粤西区域，本项目是粤东地区（汕潮揭梅）的首个拟建成的电网侧独立储能电站，能辐射整个粤东电网，具备显著的先发优势。同时，惠来、揭阳乃至整个粤东区域都是新能源装机中心，以惠来为例，惠来县拥有336 万千瓦海上风电，风电波动性极强，这种“超大容量+高比例新能源”的结构是产生调频需求的物理根源，区域调频需求旺盛，需求托底调频收入，进而支撑第一还款来源；"
            "（4）项目运维方远景能源是全球唯一同时在风电和储能领域位列 S&P Global 2025 Tier 1 的企业，2025年风机全球出货量排名全球top2、2026年一季度风机全球中标量排名全球top1，同时其储能集成系统出货量位列全球第三，处于风、储设备厂商第一梯队。此外，远景拥有GW级独立储能运维经验，运维业绩包括3.6GW/14.4GWh，能够通过运维实现本项目收益最大化；"
            "（5）远景提供运维保底协议，承诺年度运维收益不低于5,500万元。在考虑运维费后，年保底净收益仍达 5,308 万元，为偿还租金提供底部支撑。\n"
        ),
        "counterparties_block": (
            f"1、承租人——{data['lessee']}\n"
            "         承租人为实控人远景能源有限公司为在揭阳市惠来县布局独立储能电站而新成立的项目公司，暂无实质经营，征信无逾期、不良等负面记录。\n\n"
            f"         2、EPC——{data['epc']}\n"
            "         EPC方广州市哲明惠科技有限责任公司成立于2016年08月08日，位于广州市黄埔区，实控人为刘贤。EPC方注册资金为5000万元（实缴3581.18万元），是国家高新技术企业、广东省专精特新中小企业、广州开发区瞪羚企业、广州开发区首批绿色能源企业、广东省第一批“产学研”企业；主要从事风光发电、储能、充电站、钢结构、立体停车库以及加氢设施的投资、建设和运维管理等。EPC方具备电力工程施工总承包二级资质，承装（修、试）电力设施许可证（承装、承修、承试类三级），钢结构工程专业承包二级等资质，2022年-2025年期间EPC密集承接了15项光伏及储能工程建设，累计合同总额高达11.81亿元，光储一体化经验丰富，曾顺利完成48.16MWh大型储能系统的上思那琴200MW光储一体化重点工程，能保障本项目完工并网。\n"
            "         EPC为我司存量客户，2笔合作业务于2024年投放，目前还款正常。\n         \n"
            "         3、担保人——蔚蓝（揭阳）储能科技有限公司        \n"
            "         蔚蓝（揭阳）储能科技有限公司成立于2023-01-16，注册地址位于惠来县前詹镇沟疏村临港产业园兴港大道东侧20米厂区办公室101，注册资本100万元，为远景能源有限公司100%持股的全资子公司。该公司同为远景能源有限公司为在揭阳市惠来县布局独立储能电站而新成立的平台公司，目前无实际经营。\n\n"
            "         4、运维方——远景能源有限公司\n"
            "         远景能源有限公司（以下简称“远景能源”）为远景科技集团旗下的核心板块及利润中心，同为大众、媒体关注的远景系核心主体，亦为本项目实控人及运维方。远景能源是全球唯一同时在风电和储能领域位列 S&P Global 2025 Tier 1 的企业，业务矩阵包括智慧风电、智慧储能、绿色氢能、数字能源、零碳数字化解决方案。（1）风电领域，根据彭博新能源财经，远景能源2024年新增订单全球第一。截至2025年，远景能源累计装机规模100+GW， 成为全球装机规模最快突破1亿千瓦的风电整机制造商。2025年新增吊装规模为20.9GW，位列中国Top2、全球Top2。其中，海外市场进展尤为迅猛。远景能源风机海外订单连续三年占中国风机企业海外订单60%。2026年第一季度，远景能源风机中标量为全球top1。（2）储能领域，远景能源是全球领先的储能系统供应商，具备全栈的技术能力，从电芯、PCS、BMS、EMS到SCADA系统全部实现自研自制，拥有从工厂到储能电站的全产业链能力，以及全生命周期资产管理能力。2024年，远景能源在中国储能系统集成商出货量排名中位列国内市场Top 3、国际市场Top 3，在全球参与超过300个项目，出货量30+GWh，在亚太及全球市场排名Top3，在手订单50+GWh，连续六个季度被BNEF评为全球一级储能制造商。（3）氢能领域，远景正在内蒙古赤峰打造全球最大152万吨绿色氢氨项目，2025年7月，项目首期32万吨工程建成投产。（4）运维领域，远景能源面向华电、大唐、国电投等“五大六小”提供风电、储能运维服务，工商业储能电站总规模为127.42MWh；风电运维总规模5.92GW，项目客户主要是“五大六小”等央企，包括华能847MW、中电758MW、国电投401MW、大唐400MW、华电234MW、国华220MW等；独立储能运维规模合计3800MW/14400MWh。"
        ),
        "rationale_paragraph": (
            "本项目运维方优质，为新能源风储领域领军企业远景能源，能够保障本项目通过运维实现收益最大化，同时远景能源与承租人签署运维保底协议，为项目租金偿还划设底线基准；本项目为广东省电网侧独立储能电站，建成后为粤东地区首个独储电站，广东省调频市场成熟、调频收入有政策依据，粤东地区调频需求大，本项目具有区位优势、接入优势、先发优势、资产稀缺性优势，辅以“114号文”及广东省配套政策确定广东省容量电费标准，本项目第一还款来源保障性加强，项目收益性优秀，项目收益能够覆盖各期应偿还我司租金。"
        ),
    }


def build_storage_workbook_blocks(data: dict, project_name_full: str, tax_xirr_display: str) -> dict:
    lease_amount_display = data.get("lease_amount_formal") or data["lease_amount"]
    funds_use = strip_funds_use_prefix(data["funds_use"])
    highlights_clause = render_inline_summary(data.get("highlights", []), "本项目亮点在于：")
    project_specifics = (
        f"本项目属于工商业储能类直租项目，项目金额{lease_amount_display}，租赁期限{data['lease_term']}，资金用于{funds_use}。"
    )
    if highlights_clause:
        project_specifics += highlights_clause

    counterparties_block = build_storage_counterparties_block(data)
    rationale = build_storage_rationale(data)

    use_side_clause = f"，实际用电/业主方为{data['use_side']}" if data.get("use_side") else ""
    guarantor_heading = clean_counterparty_heading(data.get("guarantor", ""))
    guarantor_clause = f"，担保方为{guarantor_heading or data['guarantor']}" if data.get("guarantor") else ""
    pricing_assessment = compact_sentence(data.get("pricing_assessment", ""))
    if pricing_assessment:
        pricing_status_paragraph = f"本次申请{project_name_full}分类属于投放定价表中的新能源储能类，税后XIRR收益率为{tax_xirr_display}。{pricing_assessment}。"
    else:
        pricing_status_paragraph = (
            f"本次申请{project_name_full}分类属于投放定价表中的新能源储能类，税后XIRR收益率为{tax_xirr_display}。"
        )
    return {
        "transaction_structure_paragraph": (
            f"{project_name_full}，承租人为{data['lessee']}，EPC为{data['epc']}{use_side_clause}{guarantor_clause}，"
            f"租赁物为{data['lease_asset']}，交易金额不超过{lease_amount_display}，租赁期限{data['lease_term']}，"
            f"租金年利率为{data['annual_rate']}。租金支付方式为{data['payment_method_display']}，预付租金"
            f"{data['prepayment_ratio']}，即{data['prepayment_formal']}，资产余值{data['residual_value_formal']}，税后XIRR不低于{tax_xirr_display}。"
        ),
        "project_specifics_paragraph": project_specifics,
        "counterparties_block": counterparties_block,
        "rationale_paragraph": rationale,
        "pricing_status_paragraph": pricing_status_paragraph,
    }


def build_context(data: dict) -> dict:
    supplemental = build_runtime_context(data)
    project_name_full, project_name_bracket, tax_xirr_display = default_display_values(data)

    context = {
        "addressee": supplemental["addressee"],
        "committee_session": supplemental["committee_session"],
        "minutes_no": supplemental["minutes_no"],
        "issue_date": supplemental["issue_date"],
        "portfolio_cutoff_date": supplemental["portfolio_cutoff_date"],
        "portfolio_amount": supplemental["portfolio_amount"],
        "portfolio_weighted_tax_xirr": supplemental["portfolio_weighted_tax_xirr"],
        "reference_or_challenge_rate": supplemental["reference_or_challenge_rate"],
        "pricing_policy_year": supplemental["pricing_policy_year"],
        "project_name_full": project_name_full,
        "project_name_bracket": project_name_bracket,
        "tax_xirr_display": tax_xirr_display,
    }

    profile = data["project_profile"]
    if profile == "guiyang-pv-xlsx":
        context.update(build_guiyang_blocks(data, project_name_full, tax_xirr_display))
    elif profile == "storage-workbook-xlsx":
        context.update(build_storage_workbook_blocks(data, project_name_full, tax_xirr_display))
    elif profile == "huilai-storage-docx":
        context.update(build_huilai_blocks(data, project_name_full, tax_xirr_display))
    else:
        raise ValueError(f"Unsupported project profile: {profile}")
    return context


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Render price approval mail from extracted JSON.")
    parser.add_argument("--input", required=True, help="Path to extracted JSON.")
    parser.add_argument("--output-dir", required=True, help="Directory for rendered artifacts.")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    if not input_path.exists():
        print(f"[ERROR] Input JSON not found: {input_path}", file=sys.stderr)
        return 1

    ensure_output_dir(output_dir)

    try:
        data = load_json(input_path)
        evidence_path = output_dir / "evidence.json"
        write_json(evidence_path, data.get("evidence", {}))

        missing_fields = data.get("missing_fields", [])
        report_missing_fields = [item for item in missing_fields if item.get("source") == "report"]
        if report_missing_fields:
            missing_path = output_dir / "missing_fields.json"
            write_json(missing_path, missing_fields)
            print(f"[INFO] Missing fields remain. Wrote {missing_path}")
            print(f"[INFO] Evidence written to {evidence_path}")
            return 2

        profile = data.get("project_profile")
        if profile not in PROFILE_CONFIG:
            raise ValueError(f"Unsupported project profile: {profile}")

        context = build_context(data)
        rendered = render_template(PROFILE_CONFIG[profile]["template_path"], context)
        output_path = output_dir / "price_approval_email.txt"
        output_path.write_text(rendered)
        if missing_fields:
            missing_path = output_dir / "missing_fields.json"
            write_json(missing_path, missing_fields)
            print(f"[INFO] Draft email includes placeholders for runtime fields. Wrote {missing_path}")
        print(f"[OK] Wrote {output_path}")
        print(f"[OK] Wrote {evidence_path}")
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
