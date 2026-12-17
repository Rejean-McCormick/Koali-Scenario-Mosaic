from django.urls import path
from .ik_bridge_views import ik_interaction_ingress

from .ksm_impact import ksm_impact_ingress

urlpatterns = [path("interactions/", ik_interaction_ingress, name="ik-interactions"),
               path("ksm-return/", ksm_impact_ingress, name="ksm-impact-return")]
