"""设备应用路由。挂载前缀：/api/v1/equipment/"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.equipment import views

router = DefaultRouter()
router.register('equipments', views.EquipmentViewSet, basename='equipment')
router.register('sensor-readings', views.SensorReadingViewSet, basename='sensor-reading')
router.register('alarms', views.AlarmViewSet, basename='alarm')
router.register('maintenance-orders', views.MaintenanceOrderViewSet,
                basename='maintenance-order')
router.register('inspection-plans', views.InspectionPlanViewSet,
                basename='inspection-plan')
router.register('inspection-records', views.InspectionRecordViewSet,
                basename='inspection-record')
router.register('status-logs', views.EquipmentStatusLogViewSet, basename='status-log')
router.register('oee-records', views.OeeRecordViewSet, basename='oee-record')

urlpatterns = [
    # 工序类型字典（11 个值）
    path('step-types/', views.StepTypeView.as_view(), name='step-types'),
    # 监测页一屏拉全
    path('monitor/overview/', views.MonitorOverviewView.as_view(), name='monitor-overview'),
    # OEE 看板汇总（逐设备 + 时间加权整体值）
    path('oee/summary/', views.OeeSummaryView.as_view(), name='oee-summary'),
    path('', include(router.urls)),
]
