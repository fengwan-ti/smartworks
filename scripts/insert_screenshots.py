# -*- coding: utf-8 -*-
"""把截图自动排进 PPT：插入 3 页「系统实拍」，每页 2×2 四宫格，共 12 张。

用法：
  1. 按清单把截图存到 交付文档\\截图\\，文件名固定（见 GROUPS）
  2. 运行本脚本

设计说明：
  · 只认固定文件名；缺哪张就在对应位置画灰色「待补」框，不会崩
  · 每次运行先删掉上次插入的实拍页，可反复跑
  · 三页都插在第 6 页（「五、已完成内容」）之后
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')

from pptx import Presentation                                     # noqa: E402
from pptx.dml.color import RGBColor                               # noqa: E402
from pptx.enum.shapes import MSO_SHAPE                            # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR                    # noqa: E402
from pptx.util import Cm, Pt                                      # noqa: E402

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发'
PPT = os.path.join(ROOT, '交付文档', '中期答辩-智能车间感知分析与决策平台.pptx')
SHOT_DIR = os.path.join(ROOT, '交付文档', '截图')
BAK = PPT.replace('.pptx', '-插图前备份.pptx')

BASE = 6            # 插图位置：第 6 页之后（0 基索引 6）

# 三页实拍：(页标题, 副标题, [(文件名, 图注, 一句说明), ...])
GROUPS = [
    ('系统实拍①：平台与计划',
     '主数据 → 工艺 → 排产，一条链的上游',
     [('A1-工作台.png', '工作台', '7 个真实指标 + 10 个功能目录'),
      ('A2-工序模板.png', '工序模板', '11 条标准模板，Excel 可导入导出'),
      ('A3-排产甘特.png', '排产甘特', '4 工单 / 20 工序 / 7 次换型 / 准时率 100%'),
      ('A4-生产看板.png', '生产看板', '工单进度 + 瓶颈设备 + 齐套状态')]),
    ('系统实拍②：物流与设备',
     'AGV 调度、路径规划、设备状态，任务 1/2/3/6',
     [('B1-调度工作台.png', 'AGV 调度（任务 1/2）',
       '3 车 6 单，makespan 878.7→327.1 s（−62.8%）'),
      ('B2-路径规划.png', '路径规划（任务 3）',
       '29 节点路网，N006→N026 = 39.0 米'),
      ('B3-设备监测.png', '设备状态监测（任务 6）',
       '8 台设备 / 4 通道，4.9 万条读数'),
      ('B4-设备告警.png', '设备告警',
       '阈值触发，critical 自动开维修工单')]),
    ('系统实拍③：执行与质量',
     '报工、视觉检测、订单预测、库存，任务 4/5/7',
     [('C1-报工记录.png', '报工记录', '工序级报工，良品/不良品分开计数'),
      ('C2-视觉检测.png', '视觉检测（任务 4/5）',
       '真实缺陷图 → defect，置信度 0.99'),
      ('C3-订单预测.png', '订单预测（任务 7）',
       'SARIMA，MAPE 2.49%（最强基线 5.04%）'),
      ('C4-库存台账.png', '库存台账', '批次级库存与出入库流水')]),
]

NAVY = RGBColor(0x16, 0x2E, 0x58)
GREY = RGBColor(0x9A, 0xA7, 0xB4)
TEAL = RGBColor(0x0B, 0x7B, 0x84)

PAD_X = Cm(1.6)
CELL_W = Cm(14.6)
GAP_X = Cm(1.2)
GRID_TOP = Cm(3.3)
IMG_H = Cm(4.2)
CAP_H = Cm(1.4)
GAP_Y = Cm(0.5)


def find_layout(prs):
    for layout in prs.slide_layouts:
        name = (layout.name or '').lower()
        if 'blank' in name or '空白' in name:
            return layout
    return prs.slide_layouts[-1]


def move_slide(prs, from_idx, to_idx):
    lst = prs.slides._sldIdLst
    items = list(lst)
    item = items[from_idx]
    lst.remove(item)
    lst.insert(to_idx, item)


def delete_slide(prs, idx):
    lst = prs.slides._sldIdLst
    items = list(lst)
    prs.part.drop_rel(items[idx].rId)
    lst.remove(items[idx])


def remove_previous(prs):
    removed = 0
    for i in range(len(prs.slides) - 1, -1, -1):
        slide = list(prs.slides)[i]
        text = ' '.join(sh.text_frame.text for sh in slide.shapes
                        if sh.has_text_frame)
        if '系统实拍' in text:
            delete_slide(prs, i)
            removed += 1
    return removed


def add_title(slide, title, subtitle):
    tb = slide.shapes.add_textbox(PAD_X, Cm(0.9), Cm(30), Cm(1.6))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = title
    r.font.size = Pt(26)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'

    sb = slide.shapes.add_textbox(PAD_X, Cm(2.4), Cm(30), Cm(0.8))
    r2 = sb.text_frame.paragraphs[0].add_run()
    r2.text = subtitle
    r2.font.size = Pt(11)
    r2.font.color.rgb = TEAL


def build_group(prs, title, subtitle, shots):
    layout = find_layout(prs)
    slide = prs.slides.add_slide(layout)
    add_title(slide, title, subtitle)

    missing = []
    for i, (fname, caption, desc) in enumerate(shots):
        col, row = i % 2, i // 2
        x = PAD_X + (CELL_W + GAP_X) * col
        y = GRID_TOP + (IMG_H + CAP_H + GAP_Y) * row

        path = os.path.join(SHOT_DIR, fname)
        if os.path.exists(path):
            slide.shapes.add_picture(path, x, y, width=CELL_W, height=IMG_H)
        else:
            missing.append(fname)
            box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, CELL_W, IMG_H)
            box.fill.solid()
            box.fill.fore_color.rgb = RGBColor(0xF2, 0xF5, 0xF9)
            box.line.color.rgb = GREY
            tf = box.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = '待补：%s' % fname
            r.font.size = Pt(12)
            r.font.color.rgb = GREY

        cap = slide.shapes.add_textbox(x, y + IMG_H + Cm(0.05), CELL_W, CAP_H)
        ctf = cap.text_frame
        ctf.word_wrap = True
        ctf.margin_top = 0
        p1 = ctf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = caption
        r1.font.size = Pt(12.5)
        r1.font.bold = True
        r1.font.color.rgb = NAVY
        r1.font.name = '微软雅黑'
        p2 = ctf.add_paragraph()
        r2 = p2.add_run()
        r2.text = desc
        r2.font.size = Pt(10)
        r2.font.color.rgb = TEAL

    return slide, missing


NOTES = {
    0: ('【18 秒 · 系统实拍①：平台与计划】\n'
        '四张图按顺时针，每张一句：\n'
        '· 工作台：7 个真实指标、10 个功能目录，说明平台底座完整；\n'
        '· 工序模板：11 条标准模板，支持 Excel 导入导出，新零件只配参数不改代码；\n'
        '· 排产甘特：4 张工单、20 道工序、7 次换型，准时率 100%；\n'
        '· 生产看板：工单进度、瓶颈设备、齐套状态一屏可见。\n'
        '一句话收：这一页覆盖「主数据 → 工艺 → 排产」的上游链路。'),
    1: ('【18 秒 · 系统实拍②：物流与设备】\n'
        '· 调度工作台：任务 1/2，3 台车 6 个任务，makespan 从 878.7 秒降到 327.1 秒，缩短 62.8%；\n'
        '· 路径规划：任务 3，29 节点 48 边，N006 到 N026 是 39 米，与队友矩阵 841 格零误差；\n'
        '· 设备监测：任务 6，8 台设备 4 个通道，4.9 万条读数；\n'
        '· 设备告警：阈值触发，critical 自动开维修工单。\n'
        '一句话收：物流与设备这两块是全系统里数据量最大的部分。'),
    2: ('【18 秒 · 系统实拍③：执行与质量】\n'
        '· 报工记录：工序级报工，良品与不良品分开计数，是追溯的数据来源；\n'
        '· 视觉检测：任务 4/5，老师数据集里的真实缺陷图上传即判定，置信度 0.99，还给出缺陷框；\n'
        '· 订单预测：任务 7，SARIMA 的 MAPE 2.49%，同一口径下最强基线「同周去年」是 5.04%；\n'
        '· 库存台账：批次级库存与出入库流水。\n'
        '一句话收：七项课程任务在这三页里全部出现，每张图都能当场复核。'),
}


def main():
    os.makedirs(SHOT_DIR, exist_ok=True)
    if not os.path.exists(BAK):
        shutil.copy2(PPT, BAK)
        print('  已备份 -> %s' % os.path.basename(BAK))

    prs = Presentation(PPT)
    n = remove_previous(prs)
    if n:
        print('  已删除上次插入的实拍页 %d 张' % n)

    all_missing = []
    for gi, (title, subtitle, shots) in enumerate(GROUPS):
        slide, missing = build_group(prs, title, subtitle, shots)
        slide.notes_slide.notes_text_frame.text = NOTES[gi]
        move_slide(prs, len(prs.slides) - 1, BASE + gi)
        all_missing += missing
        print('  已插入「%s」到第 %d 页' % (title, BASE + gi + 1))

    prs.save(PPT)
    print()
    print('  当前总页数：%d' % len(prs.slides))
    if all_missing:
        print('  [待补] %d 张没找到，已画灰色占位框：' % len(all_missing))
        for m in all_missing:
            print('         ' + m)
    else:
        print('  12 张截图全部就位')


if __name__ == '__main__':
    main()
