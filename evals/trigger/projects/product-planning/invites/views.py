from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from .models import Team


@login_required
def members(request, team_id):
    team = Team.objects.get(pk=team_id)
    return JsonResponse({"members": [m.email for m in team.members.all()]})
