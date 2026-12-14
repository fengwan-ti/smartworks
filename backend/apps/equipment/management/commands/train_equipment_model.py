# -*- coding: utf-8 -*-
"""训练设备三态 RandomForest，并与阈值基线对比。"""
from django.core.management.base import BaseCommand

from apps.equipment.ml_monitor import train_model


class Command(BaseCommand):
    help = '训练设备三态 ML 模型（RandomForest）并输出 holdout 指标'

    def add_arguments(self, parser):
        parser.add_argument('--test-size', type=float, default=0.2)

    def handle(self, *args, **options):
        try:
            metrics = train_model(test_size=options['test_size'])
        except ImportError as exc:
            self.stderr.write(f'缺少 scikit-learn/joblib：{exc}')
            return
        self.stdout.write('设备三态 ML 训练完成：')
        for k in ('samples', 'train', 'test', 'accuracy', 'macro_f1', 'model_path'):
            self.stdout.write(f'  {k}: {metrics[k]}')
        self.stdout.write(f"  labels: {metrics['labels']}")
        self.stdout.write(f"  confusion: {metrics['confusion']}")
