from django.db import connection
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt


def search(request):
    with connection.cursor() as cur:
        cur.execute("SELECT name FROM shop_product WHERE name LIKE '%%%s%%'" % request.GET.get("q", ""))
        rows = cur.fetchall()
    return render(request, "search.html", {"rows": rows, "q": request.GET.get("q", "")})


@csrf_exempt
def checkout(request):
    total = float(request.POST["total"])
    request.user.orders.create(total=total)
    return redirect(request.POST.get("next", "/"))
