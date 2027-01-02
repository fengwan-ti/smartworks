# -*- coding: utf-8 -*-
"""清理 docx 里我生成时残留的 ** 标记，并把「矩阵仍是快照」那句改成已同步。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from docx import Document                                        # noqa: E402

BASE = r'C:\Users\Lenovo\Desktop\制造系统软件开发\交付文档'
FILES = ['软件测试报告-v2.2.docx', '课程总结大报告-v1.2.docx', '软件详细设计报告-v1.2.docx',
         '用户手册-v1.2.docx', '需求分析报告-v2.2.docx',
         '给BCD的信息同步-v3.1.docx', '平台总体计划-v2.1.docx']

OLD_SENT = '需求追溯矩阵 xlsx 仍是 11-30 快照，上述三处证据与状态尚未写回矩阵，需要在矩阵里同步（见交付待办）。'
NEW_SENT = '需求追溯矩阵已同步到 v1.1：完成 61 / 部分 23 / 未做 9（完成率 65.6%）。'
OLD_SENT2 = '需求追溯矩阵 xlsx 仍是 11-30 快照（三处证据要改）。'
NEW_SENT2 = '需求追溯矩阵已同步到 v1.1（61 / 23 / 9，65.6%）。'


def clean_para(p):
    for run in p.runs:
        if '**' in run.text:
            run.text = run.text.replace('**', '')


def fix_para(p):
    for run in p.runs:
        if OLD_SENT in run.text:
            run.text = run.text.replace(OLD_SENT, NEW_SENT)
        if OLD_SENT2 in run.text:
            run.text = run.text.replace(OLD_SENT2, NEW_SENT2)


for fn in FILES:
    path = os.path.join(BASE, fn)
    doc = Document(path)
    n = 0
    for p in doc.paragraphs:
        if '**' in p.text or OLD_SENT in p.text or OLD_SENT2 in p.text:
            clean_para(p)
            fix_para(p)
            n += 1
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    if '**' in p.text:
                        clean_para(p)
                        n += 1
    doc.save(path)
    print('  %-30s 处理 %d 段' % (fn, n))
