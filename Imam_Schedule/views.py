from Imam_Schedule.models import (
    Imam,
    Badal,
    Imam_Schedule,
    KhutbahSchedule,
    PRAYER_TIMES,
    Attendance,
    STATUS_CHOICES,
    ReplacementRequest,
    SwapRequest,
)
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.contrib.auth import authenticate, login as auth_login
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from datetime import datetime, date, timedelta
import calendar
from calendar import monthrange, month_name
from collections import defaultdict, OrderedDict
from django.db.models import Q,Prefetch
import platform
import requests

 
# Create your views here.
def index(request):
    city = "Kuala Lumpur"
    country = "Malaysia"
    method = 3

    try:
        response = requests.get(
            f"http://api.aladhan.com/v1/timingsByCity?city={city}&country={country}&method={method}",
            timeout=5
        )
        response.raise_for_status()
        prayer_data = response.json().get('data', {})

    except Exception as e:
        print("Error fetching prayer times:", e)
        prayer_data = {}

    return render(request, 'index.html', {'prayer_data': prayer_data})
    
def home_admin(request):
    if request.user.is_superuser:
        # Admin user
        imam_name = request.user.username
    else:
        # Regular Imam user
        try:
            imam = Imam.objects.get(user=request.user)
            imam_name = imam.imam_name
        except Imam.DoesNotExist:
            imam_name = request.user.first_name or request.user.username 

    khutbah = KhutbahSchedule.objects.first()

    # Get the latest published schedule's month
    published_qs = Imam_Schedule.objects.filter(is_published=True)

    if published_qs.exists():
        latest_date = published_qs.order_by('-date').first().date
        year = latest_date.year
        month = latest_date.month
    else:
        today = date.today()
        year = today.year
        month = today.month

    # Set date range 
    start_date = date(year, month, 1)
    end_date = date(year, month, calendar.monthrange(year, month)[1])
    month_name = calendar.month_name[month]
    current_year = year

    # Get all published schedules 
    published = Imam_Schedule.objects.filter(
        is_published=True,
        date__range=(start_date, end_date)
    ).order_by('date', 'prayer_time')

    prayer_slots = [slot[0] for slot in PRAYER_TIMES]
    rows = defaultdict(lambda: {slot: None for slot in prayer_slots})

    for s in published:
        rows[s.date][s.prayer_time] = s

    imam_schedule_list = [
        {'date': day, **cells} for day, cells in sorted(rows.items())
    ]

    return render(request, 'home_admin.html',
        {
            'imam_name':          imam_name,
            'khutbah':            khutbah,
            'imam_schedule_list': imam_schedule_list,
            'prayer_slots':       prayer_slots,
            'month_name':         month_name,   
            'year':               current_year, 
        }
    )

def view_imam(request):
    search_query = request.GET.get('search_query', '')

    if search_query:
        displaydata = Imam.objects.filter(imam_name__icontains=search_query)
    else:
        displaydata = Imam.objects.all()

    today = date.today()

    for imam in displaydata:
        # Calculate age
        if imam.imam_birthdate:
            imam.age = today.year - imam.imam_birthdate.year - (
                (today.month, today.day) < (imam.imam_birthdate.month, imam.imam_birthdate.day)
            )
        else:
            imam.age = 'N/A'

        # Calculate years of service
        if imam.service_start_date:
            imam.yos = today.year - imam.service_start_date.year - (
                (today.month, today.day) < (imam.service_start_date.month, imam.service_start_date.day)
            )
        else:
            imam.yos = 'N/A'

    return render(request, 'view_imam.html', {
        'displaydata': displaydata,
        'search_query': search_query
    })

def calculate_years(from_date):
    today = date.today()
    return today.year - from_date.year - ((today.month, today.day) < (from_date.month, from_date.day))

@transaction.atomic
def add_imam(request):
    if request.method=='POST':
        imam_name=request.POST['imam_name']
        imam_birthdate = datetime.strptime(request.POST['imam_birthdate'], '%Y-%m-%d').date()
        imam_email=request.POST['imam_email']
        imam_nophone=request.POST['imam_nophone']
        imam_address=request.POST['imam_address']
        education=request.POST['education']
        service_start_date = datetime.strptime(request.POST['service_start_date'], '%Y-%m-%d').date()
        username = request.POST['username']
        password1 = request.POST['password1']
        password2 = request.POST['password2']

        if password1 != password2:
            return render(request, 'add_imam.html', {
                'error': 'Passwords do not match'
            })

        try:
            user = User.objects.create_user(
                username=username,
                email=imam_email,
                password=password1,
            )
            # make sure user is not superuser
            user.is_staff = False
            user.is_superuser = False
            user.save()
        except Exception as e:
            return render(request, "add_imam.html", {"error": f"User error: {e}"})
        
        yos = calculate_years(service_start_date)

        try:
            Imam.objects.create(
                imam_name=imam_name,
                imam_birthdate=imam_birthdate,
                imam_email=imam_email,
                imam_nophone=imam_nophone,
                imam_address=imam_address,
                education=education,
                yos=yos,
                service_start_date=service_start_date,
                user=user
            )
            return redirect('view_imam') 
        except Exception as e:
            return render(request, 'add_imam.html', {
                'error': str(e)
            })

    return render(request, 'add_imam.html')

def update_imam(request, imam_id):
    updateid = get_object_or_404(Imam, id=imam_id)
    return render(request, "update_imam.html", {'updateid': updateid})

def updatedata_imam(request, imam_id):
    data = get_object_or_404(Imam, id=imam_id)
    today = datetime.today()
    
    # Get data
    data.imam_name = request.POST['imam_name']
    data.imam_email = request.POST['imam_email']
    data.imam_nophone = request.POST['imam_nophone']
    data.imam_address = request.POST['imam_address']
    data.education = request.POST['education']
    
    # Parse birthdate
    birthdate_str = request.POST['imam_birthdate']
    if birthdate_str:
        birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
        data.imam_birthdate = birthdate

    # Parse service start date
    service_date_str = request.POST['service_start_date']
    if service_date_str:
        service_start = datetime.strptime(service_date_str, '%Y-%m-%d').date()
        data.service_start_date = service_start
        yos = today.year - service_start.year - ((today.month, today.day) < (service_start.month, service_start.day))
        data.yos = yos

    data.save()
    return HttpResponseRedirect(reverse("view_imam"))

def delete_imam(request, imam_id):
    if request.method == 'POST':
        imam = get_object_or_404(Imam, id=imam_id)
        imam.delete()
        return redirect('view_imam')  
    return redirect('view_imam') 

def login_imam(request):
    if request.method == "POST":
        user = authenticate(request,
                         username=request.POST["username"],
                         password=request.POST["password"])
        if user is None:
            return render(request, "login.html", {"error": "Invalid credentials"})

        auth_login(request, user)

        # superusers go to admin dashboard
        if user.is_staff or user.is_superuser:
            return redirect("home_admin")

        # imam must have an Imam profile
        if not hasattr(user, "imam"):
            Imam.objects.create(user=user, imam_name=user.get_full_name() or user.username)

        return redirect("home_imam")    

    return render(request, "login.html")

def add_khutbah(request):
    imams = Imam.objects.all()

    if request.method == 'POST':
        date = request.POST['date']
        topic = request.POST['topic']
        imam_id = request.POST['imam'] 
        imam = Imam.objects.get(id=imam_id)
        script_file = request.FILES.get('script_file')

        with transaction.atomic():
            current = KhutbahSchedule.objects.first()

            if current:
                # Update existing khutbah
                current.date   = date
                current.topic  = topic
                current.khatib = imam
                if script_file:
                    current.script_file = script_file
                current.save()
            else:
                KhutbahSchedule.objects.create(
                    date=date,
                    topic=topic,
                    khatib=imam,
                    script_file=script_file
                )
            return redirect('home_admin') 

    return render(request, 'add_khutbah.html', {
        'imams': imams
    })

def view_badal(request):
    search_query = request.GET.get('search_query', '')

    if search_query:
        displaydata = Badal.objects.filter(badal_name__icontains=search_query)
    else:
        displaydata = Badal.objects.all()

    today = date.today()

    for badal in displaydata:
        # Calculate age
        if badal.badal_birthdate:
            badal.age = today.year - badal.badal_birthdate.year - (
                (today.month, today.day) < (badal.badal_birthdate.month, badal.badal_birthdate.day)
            )
        else:
            badal.age = 'N/A'

    return render(request, 'view_badal.html', {
        'displaydata': displaydata,
        'search_query': search_query
    })

def add_badal(request):
    if request.method=='POST':
        try:
            badal_name=request.POST['badal_name']
            badal_birthdate = datetime.strptime(request.POST['badal_birthdate'], '%Y-%m-%d').date()
            badal_email=request.POST['badal_email']
            badal_nophone=request.POST['badal_nophone']
            badal_address=request.POST['badal_address']

            Badal.objects.create(
                badal_name=badal_name,
                badal_birthdate=badal_birthdate,
                badal_email=badal_email,
                badal_nophone=badal_nophone,
                badal_address=badal_address
            )
            return redirect('view_badal') 

        except Exception as e:
            return render(request, 'add_badal.html', {
                'error': str(e)
            })

    return render(request, 'add_badal.html')

def delete_badal(request, badal_id):
    if request.method == 'POST':
        badal = get_object_or_404(Badal, id=badal_id)
        badal.delete()
        return redirect('view_badal')  
    return redirect('view_badal') 

def update_badal(request, badal_id):
    updateid = get_object_or_404(Badal, id=badal_id)
    return render(request, "update_badal.html", {'updateid': updateid})

def updatedata_badal(request, badal_id):
    data = get_object_or_404(Badal, id=badal_id)
    
    # Get data
    data.badal_name = request.POST['badal_name']
    data.badal_email = request.POST['badal_email']
    data.badal_nophone = request.POST['badal_nophone']
    data.badal_address = request.POST['badal_address']
    
    # Parse birthdate
    birthdate_str = request.POST['badal_birthdate']
    if birthdate_str:
        birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
        data.badal_birthdate = birthdate

    data.save()
    return HttpResponseRedirect(reverse("view_badal"))

def imam_schedule(request):
    today = date.today()
    year = today.year + 1 if today.month == 12 else today.year
    month = 1 if today.month == 12 else today.month + 1
    start_date = date(year, month, 1)
    days_in_month = calendar.monthrange(year, month)[1]
    date_range = [start_date + timedelta(days=i) for i in range(days_in_month)]

    imams = Imam.objects.all()
    badals = Badal.objects.all()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'publish':
            missing = {}      

            for d in date_range:
                date_str = d.isoformat()
                empty_slots = []

                for prayer_key, _ in PRAYER_TIMES:
                    field_name = f"{date_str}_{prayer_key}_imam"
                    if not request.POST.get(field_name):        
                        empty_slots.append(prayer_key.title())  

                if empty_slots:
                        friendly = d.strftime("%d/%m/%Y")
                        missing[friendly] = empty_slots

            if missing:
                details = "; ".join(
                    f"{day} ({', '.join(slots)})"
                    for day, slots in missing.items()
                )
                messages.error(
                    request,
                    f"Cannot publish. Incomplete prayer slots on {details}."
                )
                return redirect("imam_schedule")

        for d in date_range:
            date_str = d.isoformat()                 
            for prayer_key, _ in PRAYER_TIMES:    
                imam_id  = request.POST.get(f"{date_str}_{prayer_key}_imam")
                badal_id = request.POST.get(f"{date_str}_{prayer_key}_badal")

                if imam_id or badal_id:
                    Imam_Schedule.objects.update_or_create(
                        date=d,
                        prayer_time=prayer_key,
                        defaults={
                            'imam_id':  int(imam_id)  if imam_id  else None,
                            'badal_id': int(badal_id) if badal_id else None,
                            'is_published': (action == 'publish'),
                        }
                    )

        return redirect('home_admin' if action == 'publish' else 'imam_schedule')

    schedule_dict = {}
    for s in Imam_Schedule.objects.filter(date__in=date_range):
        key = f"{s.date.isoformat()}_{s.prayer_time}"
        schedule_dict[key] = {
            'imam_id':  s.imam_id,
            'badal_id': s.badal_id,
        }

    return render(
        request,
        'imam_schedule.html',
        {
            'date_range':   date_range,
            'prayer_times': PRAYER_TIMES,
            'imams': imams,
            'badals': badals,
            'schedule_dict': schedule_dict,
            "month_name":     calendar.month_name[month],
            "year":           year,
        }
    )

def home_imam(request):
    if request.user.is_superuser:
        # Admin user
        imam_name = request.user.first_name or request.user.username
    else:
        # Regular Imam user
        try:
            imam = Imam.objects.get(user=request.user)
            imam_name = imam.imam_name
        except Imam.DoesNotExist:
            imam_name = request.user.first_name or request.user.username 

    khutbah = KhutbahSchedule.objects.first()

    # Get the latest published schedule's month
    published_qs = Imam_Schedule.objects.filter(is_published=True)

    if published_qs.exists():
        latest_date = published_qs.order_by('-date').first().date
        year = latest_date.year
        month = latest_date.month
    else:
        today = date.today()
        year = today.year
        month = today.month

    # Set date range 
    start_date = date(year, month, 1)
    end_date = date(year, month, calendar.monthrange(year, month)[1])
    month_name = calendar.month_name[month]
    current_year = year

    # Get all published schedules 
    published = Imam_Schedule.objects.filter(
        is_published=True,
        date__range=(start_date, end_date)
    ).order_by('date', 'prayer_time')

    prayer_slots = [slot[0] for slot in PRAYER_TIMES]
    rows = defaultdict(lambda: {slot: None for slot in prayer_slots})

    for s in published:
        rows[s.date][s.prayer_time] = s

    imam_schedule_list = [
        {'date': day, **cells} for day, cells in sorted(rows.items())
    ]

    return render(request, 'home_imam.html',
        {
            'imam_name':          imam_name,
            'khutbah':            khutbah,
            'imam_schedule_list': imam_schedule_list,
            'prayer_slots':       prayer_slots,
            'month_name':         month_name,   
            'year':               current_year, 
        }
    )

@login_required
def my_schedule(request):

    imam = get_object_or_404(Imam, user=request.user)
    today = date.today()

    schedules = Imam_Schedule.objects.filter(
        imam=imam,
        is_published=True,
        date__year=today.year,
        date__month=today.month
    ).prefetch_related(
        Prefetch('attendance_set', queryset=Attendance.objects.filter(imam=imam))
    ).order_by('date', 'prayer_time')

    schedules_by_date_prayer = defaultdict(dict)
    schedule_dates = []

    for s in schedules:
        s.my_attendance = s.attendance_set.first() 
        schedules_by_date_prayer[s.date][s.prayer_time] = s
        if s.date not in schedule_dates:
            schedule_dates.append(s.date)

    schedule_dates.sort()

    return render(request, 'my_schedule.html', {
        'schedules_by_date_prayer': schedules_by_date_prayer,
        'schedule_dates': schedule_dates,
        'prayer_times': PRAYER_TIMES,
    })

@login_required
def mark_attendance(request, schedule_id):
    imam = get_object_or_404(Imam, user=request.user)
    schedule = get_object_or_404(Imam_Schedule, id=schedule_id)

    # Prevent duplicate attendance
    Attendance.objects.get_or_create(
        imam=imam,
        schedule=schedule,
        defaults={
            'date': schedule.date
        }
    )

    messages.success(request, "Your attendance has been successfully recorded.")
    return redirect('my_schedule')


@login_required
def attendance_reports(request):
    if not request.user.is_superuser:
        return redirect('home_imam')

    # Get all attendance dates
    attendance_dates = Attendance.objects.values_list('schedule__date', flat=True).distinct().order_by('schedule__date')

    grouped_weeks = OrderedDict()

    if attendance_dates.exists():
        first_date = attendance_dates.first()
        last_date = attendance_dates.last()

        current = first_date
        while current <= last_date:
            start = current
            end = min(current + timedelta(days=6), last_date)

            # Use different string format format depending on OS
            if platform.system() == 'Windows':
                label = f"{start.strftime('%#d %B')} to {end.strftime('%#d %B %Y')}"
            else:
                label = f"{start.strftime('%-d %B')} to {end.strftime('%-d %B %Y')}"

            grouped_weeks[label] = Attendance.objects.filter(schedule__date__range=(start, end)).order_by('schedule__date')
            current = end + timedelta(days=1)

    return render(request, 'attendance.html', {
        'grouped_weeks': grouped_weeks
    })

@login_required
def weekly_report(request, week):
    if not request.user.is_superuser:
        return redirect('home_imam')
    # Parse dates
    try:
        parts = week.split(" to ")
        start_date = datetime.strptime(parts[0] + f" {date.today().year}", "%d %B %Y").date()
        end_date = datetime.strptime(parts[1], "%d %B %Y").date()
    except Exception:
        return HttpResponse("Invalid week format")

    queryset = Attendance.objects.filter(schedule__date__range=(start_date, end_date))

    # Search filter
    search_query = request.GET.get('search', '').strip()
    if search_query:
        queryset = queryset.filter(
            Q(imam__imam_name__icontains=search_query) |
            Q(schedule__prayer_time__icontains=search_query)
        )

    return render(request, 'report.html', {
        'attendances': queryset,
        'week': week,
    })

@login_required
def request_replacement(request):
    imam = get_object_or_404(Imam, user=request.user)

    if request.method == 'POST':
        # Get form data
        date_str = request.POST.get('date')
        reason = request.POST.get('reason')
        prayer_time = request.POST.get('prayer_time')

        if not date_str or not prayer_time or not reason:
            messages.error(request, "All fields are required.")
            return redirect('request_replacement')

        try:
            request_date = date.fromisoformat(date_str)
        except ValueError:
            messages.error(request, "Invalid date format.")
            return redirect('request_replacement')

        # Prevent duplicate requests from same imam on same slot
        if ReplacementRequest.objects.filter(
            imam=imam,
            date=request_date,
            prayer_time=prayer_time,
            status='pending'
        ).exists():
            messages.error(request, "You already have a pending request for this date and prayer time.")
            return redirect('information_page')

        # Create the replacement request
        ReplacementRequest.objects.create(
            imam=imam,
            date=request_date,
            prayer_time=prayer_time,
            reason=reason,
            status='pending',
        )

        messages.success(request, "Your replacement request was submitted successfully!")
        return redirect('information_page')

    return render(request, 'request_replacement.html', {
        'prayer_times': PRAYER_TIMES
    })

@login_required
def information_page(request):
    logged_in_imam = get_object_or_404(Imam, user=request.user)

    # Replacement Requests (not your own)
    replacement_requests_list = ReplacementRequest.objects.filter(
        status='pending'
    ).exclude(imam=logged_in_imam).exclude(declined_by=logged_in_imam)

    # This Imam's Replacement Requests
    my_requests = ReplacementRequest.objects.filter(
        imam=logged_in_imam
    ).order_by('-date')

    # My Swap Requests
    my_swap_requests = SwapRequest.objects.filter(
        requester=logged_in_imam
    ).order_by('-requester_date')

    swap_requests_list = SwapRequest.objects.filter(
        target_imam=logged_in_imam,
        status='pending'
    ).order_by('requester_date')

    return render(request, 'information.html', {
        'replacement_requests_list': replacement_requests_list,
        'my_requests': my_requests,
        'my_swap_requests': my_swap_requests,
        'swap_requests_list': swap_requests_list,
    })

@login_required
def accept_request(request, req_id):
    req = get_object_or_404(ReplacementRequest, id=req_id)

    # Get the Imam who is accepting this request
    accepted_imam = get_object_or_404(Imam, user=request.user)

    # Check if this imam already has any schedule on the same date
    existing = Imam_Schedule.objects.filter(
        date=req.date,
        imam=accepted_imam
    ).exists()

    if existing:
        messages.error(
            request,
            "You already have a schedule on that day. Cannot accept."
        )
        return redirect('information_page')

    req.status = 'accepted'
    req.accepted_by = accepted_imam
    req.save()

    try:
        schedule = Imam_Schedule.objects.get(
            date=req.date,
            prayer_time=req.prayer_time
        )
        schedule.imam = accepted_imam
        schedule.is_published = True  
        schedule.save()

        messages.success(
            request,
            f"You accepted and will lead {req.get_prayer_time_display()} prayer on {req.date}."
        )
    except Imam_Schedule.DoesNotExist:
        messages.warning(
            request,
            f"No existing schedule found for {req.date} ({req.get_prayer_time_display()})."
        )

    return redirect('information_page')

@login_required
def decline_request(request, req_id):
    req = get_object_or_404(ReplacementRequest, id=req_id)
    declining_imam = get_object_or_404(Imam, user=request.user)

    # Add the declining imam
    req.declined_by.add(declining_imam)

    # Check if it was already accepted or skip decline logic
    if req.status == 'accepted':
        messages.info(request, "This request has already been accepted.")
        return redirect('information_page')

    # Get total imams except the requester
    other_imams = Imam.objects.exclude(id=req.imam.id)
    
    # Check if all imams (except requester) have declined
    if req.declined_by.count() >= other_imams.count():
        req.status = 'declined_by_all'
        req.save()

    messages.info(request, f"You declined replacement request for {req.date} ({req.get_prayer_time_display()}).")
    return redirect('information_page')

@login_required
def request_swap(request):
    imam = get_object_or_404(Imam, user=request.user)

    if request.method == 'POST':
        requester_date = request.POST.get('requester_date')
        requester_prayer_time = request.POST.get('requester_prayer_time')
        target_date = request.POST.get('target_date')
        target_prayer_time = request.POST.get('target_prayer_time')
        target_imam_id = request.POST.get('target_imam')
        reason = request.POST.get('reason')

        if SwapRequest.objects.filter(
            requester=imam,
            target_imam_id=target_imam_id,
            requester_date=requester_date,
            requester_prayer_time=requester_prayer_time,
            target_date=target_date,
            target_prayer_time=target_prayer_time,
            status='pending'
        ).exists():
            messages.error(request, "A similar pending swap already exists.")
        else:
            SwapRequest.objects.create(
                requester=imam,
                target_imam_id=target_imam_id,
                requester_date=requester_date,
                requester_prayer_time=requester_prayer_time,
                target_date=target_date,
                target_prayer_time=target_prayer_time,
                reason=reason
            )
            messages.success(request, "Swap request sent.")
        return redirect('information_page')

    return render(request, 'request_swap.html', {
        'prayer_times': PRAYER_TIMES,
        'imams': Imam.objects.exclude(id=imam.id)
    })

@login_required
def respond_swap_request(request, req_id):
    req = get_object_or_404(SwapRequest, id=req_id, target_imam__user=request.user)

    if request.method == 'POST':
        if request.POST.get('action') == 'accept':
            # Fetch both schedule records
            s1 = Imam_Schedule.objects.filter(
                date=req.requester_date,
                prayer_time=req.requester_prayer_time,
                imam=req.requester
            ).first()

            s2 = Imam_Schedule.objects.filter(
                date=req.target_date,
                prayer_time=req.target_prayer_time,
                imam=req.target_imam
            ).first()

            if s1 and s2:
                # Swap imams
                s1.imam, s2.imam = s2.imam, s1.imam
                s1.save()
                s2.save()
                req.status = 'accepted'
                req.save()
                messages.success(request, "Swap request accepted and schedules updated.")
            else:
                messages.error(request, "Swap failed — schedules not found.")

        else:
            req.status = 'declined'
            req.save()
            messages.info(request, "Swap request declined.")

    return redirect('information_page')

@login_required
@transaction.atomic
def imam_profile(request):
    imam = get_object_or_404(Imam, user=request.user)

    if request.method == 'POST':
        imam.imam_name = request.POST['imam_name']
        imam.imam_email = request.POST['imam_email']
        imam.imam_nophone = request.POST['imam_nophone']
        imam.imam_address = request.POST['imam_address']
        imam.education = request.POST['education']

        # Parse birthdate
        birthdate_str = request.POST['imam_birthdate']
        if birthdate_str:
            birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
            imam.imam_birthdate = birthdate

        # Parse service start date
        service_date_str = request.POST['service_start_date']
        if service_date_str:
            service_start = datetime.strptime(service_date_str, '%Y-%m-%d').date()
            imam.service_start_date = service_start
            yos = calculate_years(service_start)
            imam.yos = yos
                
        if 'imam_image' in request.FILES:
            imam.imam_image = request.FILES['imam_image']

        imam.save()
        messages.success(request, "Profile updated successfully.")
        return redirect('imam_profile')

    return render(request, 'imam_profile.html', {'imam': imam})

def imam_bio(request):
    search_query = request.GET.get('search_query', '')

    if search_query:
        displaydata = Imam.objects.filter(imam_name__icontains=search_query)
    else:
        displaydata = Imam.objects.all()

    today = date.today()

    for imam in displaydata:
        # Calculate age
        if imam.imam_birthdate:
            imam.age = today.year - imam.imam_birthdate.year - (
                (today.month, today.day) < (imam.imam_birthdate.month, imam.imam_birthdate.day)
            )
        else:
            imam.age = 'N/A'

        # Calculate years of service
        if imam.service_start_date:
            imam.yos = today.year - imam.service_start_date.year - (
                (today.month, today.day) < (imam.service_start_date.month, imam.service_start_date.day)
            )
        else:
            imam.yos = 'N/A'

    return render(request, 'imam_bio.html', {
        'displaydata': displaydata,
        'search_query': search_query
    })

def user_prayer_schedule(request):
    # Get the latest published schedule's month
    published_qs = Imam_Schedule.objects.filter(is_published=True)

    if published_qs.exists():
        latest_date = published_qs.order_by('-date').first().date
        year = latest_date.year
        month = latest_date.month
    else:
        today = date.today()
        year = today.year
        month = today.month

    # Set date range 
    start_date = date(year, month, 1)
    end_date = date(year, month, calendar.monthrange(year, month)[1])
    month_name = calendar.month_name[month]
    current_year = year

    # Get all published schedules 
    published = Imam_Schedule.objects.filter(
        is_published=True,
        date__range=(start_date, end_date)
    ).order_by('date', 'prayer_time')

    prayer_slots = [slot[0] for slot in PRAYER_TIMES]
    rows = defaultdict(lambda: {slot: None for slot in prayer_slots})

    for s in published:
        rows[s.date][s.prayer_time] = s

    imam_schedule_list = [
        {'date': day, **cells} for day, cells in sorted(rows.items())
    ]

    return render(request, 'user_prayer_schedule.html',
        {
            'imam_schedule_list': imam_schedule_list,
            'prayer_slots':       prayer_slots,
            'month_name':         month_name,   
            'year':               current_year, 
        }
    )

def  user_khutbah(request):
    khutbah = KhutbahSchedule.objects.first()

    return render(request, 'user_khutbah.html',{'khutbah':khutbah})
    