from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from apps.alunos.models import Aluno
from apps.assinaturas.features import (
    RECURSO_ASSISTENTE,
    RECURSO_CADERNO,
    RECURSO_RESPONSAVEIS,
    RECURSO_TELEGRAM,
    aluno_tem_recurso,
)

PLAN_UPGRADE_DETAIL = {
    "code": "PLAN_UPGRADE_REQUIRED",
    "message": "Esta funcionalidade está disponível no StudyHub Plus.",
    "required_plan": "PLUS",
}


class HasPlusFeature(BasePermission):
    """Exige StudyHub Plus. Use `feature` na subclasse ou `view.plus_feature`."""

    feature = None
    message = PLAN_UPGRADE_DETAIL

    def has_permission(self, request, view):
        feature = getattr(view, "plus_feature", None) or self.feature
        if not feature:
            return True
        user = request.user
        if not (
            user
            and getattr(user, "is_authenticated", False)
            and isinstance(user, Aluno)
        ):
            return False
        if aluno_tem_recurso(user, feature):
            return True
        raise PermissionDenied(detail=PLAN_UPGRADE_DETAIL)


class RequiresCadernoPlus(HasPlusFeature):
    feature = RECURSO_CADERNO


class RequiresAssistentePlus(HasPlusFeature):
    feature = RECURSO_ASSISTENTE


class RequiresTelegramPlus(HasPlusFeature):
    feature = RECURSO_TELEGRAM


class RequiresResponsaveisPlus(HasPlusFeature):
    feature = RECURSO_RESPONSAVEIS
