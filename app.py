from flask import Flask, request, jsonify, render_template, session, redirect, url_for, send_file, flash
from dynamodb import users_table, bookings_table
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta
import re
import hashlib
import hmac
import boto3
import uuid
import secrets
import math
import json
import time
import urllib.parse
import urllib.request
import os
import smtplib
from email.message import EmailMessage
from decimal import Decimal
from io import BytesIO
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def send_email(
    recipient,
    subject,
    body,
    attachment_bytes=None,
    attachment_name="TravelGo-Booking-Confirmation.pdf"
):
    """Send an email through the dedicated TravelGo Gmail account."""
    sender = os.environ.get("TRAVELGO_EMAIL")
    password = os.environ.get("TRAVELGO_APP_PASSWORD")

    if not sender or not password:
        raise RuntimeError("TravelGo email configuration is missing.")

    if not isinstance(recipient, str) or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", recipient
    ):
        raise ValueError("Invalid email recipient.")

    if not isinstance(subject, str) or "\\n" in subject or "\\r" in subject:
        raise ValueError("Invalid email subject.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"TravelGo Notifications <{sender}>"
    message["To"] = recipient
    message.set_content(body)

    if attachment_bytes is not None:
        if not isinstance(attachment_bytes, bytes):
            raise ValueError("Email attachment must be bytes.")

        message.add_attachment(
            attachment_bytes,
            maintype="application",
            subtype="pdf",
            filename=attachment_name
        )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(sender, password)
        smtp.send_message(message)

    app.logger.info("TravelGo email sent successfully.")
    return True


HOTEL_CATALOG = {
    "travelgo-grand": {
        "name": "TravelGo Grand",
        "rooms": {
            "Standard": 2000,
            "Deluxe": 3000,
            "Suite": 5000
        }
    },
    "city-comfort": {
        "name": "City Comfort Inn",
        "rooms": {
            "Standard": 1200,
            "Deluxe": 1800,
            "Suite": 3000
        }
    },
    "royal-stay": {
        "name": "Royal Stay",
        "rooms": {
            "Standard": 2500,
            "Deluxe": 3500,
            "Suite": 6000
        }
    }
}


def create_booking_pdf(booking):
    """Generate a clearly labelled TravelGo demo booking confirmation."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    page_width, page_height = A4

    left = 48
    y = page_height - 55
    is_hotel = booking.get("booking_type") == "Hotel"

    def line(text, size=10, gap=19, bold=False):
        nonlocal y

        if y < 65:
            pdf.showPage()
            y = page_height - 55

        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(left, y, str(text)[:105])
        y -= gap

    pdf.setTitle("TravelGo Demo Booking Confirmation")

    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(left, y, "travelgo")
    y -= 28

    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(left, y, "Booking confirmation")
    y -= 24

    line("DEMO DOCUMENT - NOT VALID FOR TRAVEL OR HOTEL CHECK-IN", 9, 25, True)
    line("This is a student project demonstration, not a real reservation.", 9, 22)

    pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
    pdf.line(left, y, page_width - left, y)
    y -= 24

    line("BOOKING DETAILS", 12, 23, True)
    line(f"Booking reference: {booking.get('booking_id', '')}")
    line(f"Booking type: {booking.get('booking_type', '')}")

    if is_hotel:
        line(f"Hotel: {booking.get('hotel_name', '')}")
        line(f"Location: {booking.get('hotel_location', '')}")
        line(f"Room category: {booking.get('room_type', '')}")
        line(f"Check-in: {booking.get('check_in', '')}")
        line(f"Check-out: {booking.get('check_out', '')}")
        line(f"Number of nights: {booking.get('nights', '')}")
        line(f"Rooms booked: {booking.get('rooms', '')}")
        line(f"Guests: {booking.get('passengers', '')}")
    else:
        line(f"From: {booking.get('source', '')}")
        line(f"To: {booking.get('destination', '')}")
        line(f"Travel date: {booking.get('travel_date', '')}")
        line(f"Passengers: {booking.get('passengers', '')}")

    line(f"Booking status: {booking.get('status', '')}")
    line(f"Payment status: {booking.get('payment_status', '')}")
    line(f"Payment reference: {booking.get('payment_reference', '')}")
    line(f"Payment date: {booking.get('paid_at', '')}", 9, 24)

    line("GUEST DETAILS" if is_hotel else "PASSENGER DETAILS", 12, 23, True)

    for index, passenger in enumerate(
        booking.get("passenger_details", []), start=1
    ):
        line(
            f"{index}. {passenger.get('name', '')} | "
            f"Age: {passenger.get('age', '')} | "
            f"Gender: {passenger.get('gender', '')}",
            9,
            17
        )

    if is_hotel:
        pricing = booking.get("hotel_pricing_details", {})

        if isinstance(pricing, dict):
            line("HOTEL PRICE BREAKDOWN", 12, 23, True)
            line(
                f"Price per room per night: INR "
                f"{pricing.get('price_per_room_per_night', 0)}"
            )
            line(f"Number of rooms: {pricing.get('rooms', 0)}")
            line(f"Number of nights: {pricing.get('nights', 0)}")
            line(f"Room subtotal: INR {pricing.get('room_subtotal', 0)}")
            line(f"Tax (5%): INR {pricing.get('tax', 0)}")
            line(f"Service fee: INR {pricing.get('service_fee', 0)}")
            line(
                f"Total payable: INR {booking.get('total_amount', 0)}",
                12, 23, True
            )
            line("Hotel names and prices are illustrative demonstration data.", 8, 20)
    else:
        fare = booking.get("fare_details")

        if isinstance(fare, dict):
            line("FARE BREAKDOWN", 12, 23, True)
            line(f"Estimated distance: {fare.get('distance_km', '-')} km")
            line(f"Fare per ticket: INR {fare.get('fare_per_ticket', 0)}")
            line(f"Ticket subtotal: INR {fare.get('subtotal', 0)}")
            line(f"Promo code: {fare.get('coupon_code') or 'None'}")
            line(f"Discount: INR {fare.get('discount_amount', 0)}")
            line(
                f"Subtotal after discount: INR "
                f"{fare.get('discounted_subtotal', fare.get('subtotal', 0))}"
            )
            line(f"Tax: INR {fare.get('tax', 0)}")
            line(f"Service fee: INR {fare.get('service_fee', 0)}")
            line(
                f"Total payable: INR {booking.get('total_amount', 0)}",
                12, 23, True
            )
            line("Pricing is an illustrative estimate, not a live operator quote.", 8, 20)

    pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
    pdf.line(left, 52, page_width - left, 52)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(
        left,
        38,
        "TravelGo student project | Demo confirmation only | Not valid for travel"
    )

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


AWS_REGION = "ap-southeast-2"
SNS_TOPIC_ARN = "arn:aws:sns:ap-southeast-2:418729923827:TravelGoNotifications"

sns_client = boto3.client("sns", region_name=AWS_REGION)


def get_user_notification_topic(email):
    topic_name = "TravelGoUserNotifications-" + uuid.uuid5(
        uuid.NAMESPACE_DNS, email.lower()
    ).hex

    response = sns_client.create_topic(Name=topic_name)
    topic_arn = response["TopicArn"]

    sns_client.subscribe(
        TopicArn=topic_arn,
        Protocol="email",
        Endpoint=email,
        ReturnSubscriptionArn=True
    )

    return topic_arn


def send_notification(email, subject, message):
    try:
        response = users_table.get_item(Key={"email": email})
        user = response.get("Item")

        if not user:
            print("Notification skipped: user not found.")
            return

        topic_arn = user.get("notification_topic_arn")

        if not topic_arn:
            topic_arn = get_user_notification_topic(email)
            users_table.update_item(
                Key={"email": email},
                UpdateExpression="SET notification_topic_arn = :topic",
                ExpressionAttributeValues={":topic": topic_arn}
            )

        sns_client.publish(
            TopicArn=topic_arn,
            Subject=subject,
            Message=message
        )

        print("User-specific SNS notification published successfully.")

    except Exception as error:
        app.logger.exception("SNS notification failed.")


import fcntl


GEO_CACHE_FILE = "/home/ec2-user/TravelGo/.travelgo_geo_cache.json"


def geocode_city(city):
    """Resolve a city using OpenStreetMap Nominatim with shared caching."""
    lock_path = GEO_CACHE_FILE + ".lock"

    with open(lock_path, "a+") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)

        try:
            with open(GEO_CACHE_FILE, "r") as cache_file:
                cache = json.load(cache_file)
        except (FileNotFoundError, json.JSONDecodeError):
            cache = {"cities": {}, "last_request": 0}

        key = city.strip().lower()
        if key in cache["cities"]:
            return cache["cities"][key]

        wait = 1.1 - (time.time() - cache.get("last_request", 0))
        if wait > 0:
            time.sleep(wait)

        params = urllib.parse.urlencode({
            "q": city,
            "format": "jsonv2",
            "limit": 1
        })
        url = "https://nominatim.openstreetmap.org/search?" + params
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "TravelGoStudentProject/1.0"}
        )

        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                results = json.loads(response.read().decode("utf-8"))
            cache["last_request"] = time.time()

            if not results:
                return None

            location = {
                "lat": float(results[0]["lat"]),
                "lon": float(results[0]["lon"]),
                "display_name": results[0].get("display_name", city)
            }
            cache["cities"][key] = location

            with open(GEO_CACHE_FILE, "w") as cache_file:
                json.dump(cache, cache_file)

            return location

        except Exception:
            app.logger.exception("City geocoding failed.")
            return None


def haversine_km(origin, destination):
    """Calculate great-circle distance in kilometres."""
    radius = 6371.0
    lat1, lon1 = math.radians(origin["lat"]), math.radians(origin["lon"])
    lat2, lon2 = math.radians(destination["lat"]), math.radians(destination["lon"])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    value = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def road_distance_km(origin, destination):
    """Get a driving route from the public OSRM demo service."""
    coordinates = (
        f'{origin["lon"]},{origin["lat"]};'
        f'{destination["lon"]},{destination["lat"]}'
    )
    url = (
        "https://router.project-osrm.org/route/v1/driving/"
        + coordinates
        + "?overview=false"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "TravelGoStudentProject/1.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))

        if result.get("code") == "Ok" and result.get("routes"):
            return result["routes"][0]["distance"] / 1000

    except Exception:
        app.logger.warning("Road routing unavailable; using fallback distance.")

    return None


def calculate_demo_fare(booking_type, distance_km, passengers):
    """Calculate illustrative INR fares. These are not provider quotes."""
    rates = {
        "Flight": {"base": 1800, "per_km": 4.50},
        "Train": {"base": 120, "per_km": 1.20},
        "Bus": {"base": 100, "per_km": 1.10}
    }

    if booking_type not in rates:
        raise ValueError("Pricing is not available for this booking type.")

    rate = rates[booking_type]
    per_ticket = round(rate["base"] + distance_km * rate["per_km"])
    subtotal = per_ticket * passengers
    tax = round(subtotal * 0.05)
    service_fee = 49
    total = subtotal + tax + service_fee

    return {
        "currency": "INR",
        "distance_km": round(distance_km),
        "fare_per_ticket": per_ticket,
        "passengers": passengers,
        "subtotal": subtotal,
        "tax_rate_percent": 5,
        "tax": tax,
        "service_fee": service_fee,
        "total": total,
        "pricing_notice": "Illustrative demo estimate, not a live operator quote."
    }



DEMO_COUPONS = {
    "TRAVEL10": {"discount_percent": 10},
    "WELCOME15": {"discount_percent": 15}
}


def apply_demo_coupon(fare, coupon_code=""):
    """Validate a demo coupon and recalculate tax and final fare."""
    if not isinstance(coupon_code, str):
        raise ValueError("Invalid coupon code.")

    coupon_code = coupon_code.strip().upper()

    if len(coupon_code) > 30:
        raise ValueError("Coupon code is too long.")

    updated = dict(fare)

    if coupon_code:
        coupon = DEMO_COUPONS.get(coupon_code)
        if not coupon:
            raise ValueError(
                "This coupon code is invalid. Please check and try again."
            )
        discount_percent = coupon["discount_percent"]
    else:
        discount_percent = 0

    subtotal = int(fare["subtotal"])
    discount_amount = round(subtotal * discount_percent / 100)
    discounted_subtotal = subtotal - discount_amount
    tax_rate = int(fare["tax_rate_percent"])
    tax = round(discounted_subtotal * tax_rate / 100)
    service_fee = int(fare["service_fee"])

    updated.update({
        "coupon_code": coupon_code,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "discounted_subtotal": discounted_subtotal,
        "tax": tax,
        "total": discounted_subtotal + tax + service_fee
    })

    return updated


def get_demo_fare(booking_type, source, destination, passengers):
    origin = geocode_city(source)
    target = geocode_city(destination)

    if not origin or not target:
        raise ValueError(
            "We couldn't identify one of these locations. "
            "Please enter a recognised city name."
        )

    air_distance = haversine_km(origin, target)

    if air_distance < 1:
        raise ValueError("Origin and destination must be different locations.")

    if booking_type == "Flight":
        distance = air_distance
        distance_method = "Straight-line air distance estimate"

    elif booking_type == "Train":
        distance = air_distance * 1.25
        distance_method = "Estimated rail distance"

    elif booking_type == "Bus":
        distance = road_distance_km(origin, target)
        if distance is None:
            distance = air_distance * 1.35
            distance_method = "Estimated road distance"
        else:
            distance_method = "Road route distance"

    else:
        raise ValueError("Distance-based pricing supports Flight, Train and Bus.")

    fare = calculate_demo_fare(booking_type, distance, passengers)
    fare["distance_method"] = distance_method
    fare["origin"] = origin["display_name"]
    fare["destination"] = target["display_name"]
    return fare


app = Flask(__name__)

with open(".secret_key", "r") as key_file:
    app.secret_key = key_file.read().strip()

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
    MAX_CONTENT_LENGTH=1 * 1024 * 1024
)


@app.route("/estimate-fare", methods=["POST"])
def estimate_fare():
    if "user_email" not in session:
        return jsonify({"message": "Please log in first."}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    booking_type = data.get("booking_type")
    source = data.get("source")
    destination = data.get("destination")
    passengers_value = data.get("passengers")

    if booking_type not in ["Flight", "Train", "Bus"]:
        return jsonify({"message": "Select Flight, Train or Bus."}), 400

    if not all(isinstance(value, str) for value in (source, destination)):
        return jsonify({"message": "Enter valid origin and destination."}), 400

    source = source.strip()
    destination = destination.strip()

    if not source or not destination or len(source) > 100 or len(destination) > 100:
        return jsonify({"message": "Enter valid city names (maximum 100 characters)."}), 400

    if source.casefold() == destination.casefold():
        return jsonify({"message": "Origin and destination must differ."}), 400

    try:
        if isinstance(passengers_value, bool):
            raise ValueError
        passengers = int(passengers_value)
        if passengers < 1 or passengers > 10:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"message": "Passenger count must be between 1 and 10."}), 400

    try:
        coupon_code = data.get("coupon_code", "")
        if not isinstance(coupon_code, str):
            return jsonify({"message": "Invalid coupon code."}), 400

        fare = get_demo_fare(
            booking_type, source, destination, passengers
        )
        fare = apply_demo_coupon(fare, coupon_code)
        return jsonify({"fare": fare}), 200

    except ValueError as error:
        return jsonify({"message": str(error)}), 400

    except Exception:
        app.logger.exception("Fare estimation failed.")
        return jsonify({"message": "Unable to calculate the fare right now."}), 503


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    return response


@app.before_request
def csrf_protect():
    if request.method == "POST":
        submitted_token = (
            request.headers.get("X-CSRF-Token")
            or request.form.get("csrf_token")
        )
        session_token = session.get("csrf_token")

        if (
            not submitted_token
            or not session_token
            or not secrets.compare_digest(submitted_token, session_token)
        ):
            return jsonify({"message": "Invalid or missing CSRF token."}), 403


@app.context_processor
def inject_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)

    return {"csrf_token": session["csrf_token"]}


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/test-db")
def test_db():
    if "user_email" not in session:
        return jsonify({"message": "Please log in first."}), 401

    try:
        users_table.load()
        bookings_table.load()
        return jsonify({
            "status": "success",
            "message": "TravelGo database connection successful."
        })
    except Exception:
        app.logger.exception("TravelGo database connectivity check failed.")
        return jsonify({
            "status": "error",
            "message": "Database connectivity check failed."
        }), 500


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not all(isinstance(value, str) for value in (name, email, password)):
        return jsonify({"message": "All fields must contain valid text."}), 400

    name = name.strip()
    email = email.strip().lower()

    if not name or not email or not password:
        return jsonify({"message": "All fields are required."}), 400

    if len(name) > 80:
        return jsonify({"message": "Name cannot exceed 80 characters."}), 400

    if len(email) > 254:
        return jsonify({"message": "Email cannot exceed 254 characters."}), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"message": "Enter a valid email address."}), 400

    if len(password) < 8 or len(password) > 128:
        return jsonify({"message": "Password must be between 8 and 128 characters."}), 400

    existing_user = users_table.get_item(Key={"email": email})

    if "Item" in existing_user:
        return jsonify({"message": "Email already registered."}), 409

    users_table.put_item(
        Item={
            "email": email,
            "name": name,
            "password": generate_password_hash(password)
        },
        ConditionExpression="attribute_not_exists(email)"
    )

    return jsonify({"message": "Registration successful!"}), 201


def make_login_otp_hash(email, challenge_id, otp):
    message = f"{email}:{challenge_id}:{otp}".encode("utf-8")
    key = app.secret_key.encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def clear_login_otp(email, challenge_id):
    try:
        users_table.update_item(
            Key={"email": email},
            UpdateExpression=(
                "REMOVE login_otp_hash, login_otp_expires_at, "
                "login_otp_attempts, login_otp_last_sent_at, "
                "login_otp_challenge_id"
            ),
            ConditionExpression="login_otp_challenge_id = :challenge",
            ExpressionAttributeValues={":challenge": challenge_id}
        )
    except Exception:
        app.logger.exception("Unable to clear login OTP challenge.")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"message": "Email and password are required."}), 400

    email = email.strip().lower()

    if not email or not password:
        return jsonify({"message": "Email and password are required."}), 400

    if len(email) > 254 or len(password) > 128:
        return jsonify({"message": "Invalid email or password."}), 400

    response = users_table.get_item(Key={"email": email})
    user = response.get("Item")

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"message": "Invalid email or password."}), 401

    now = int(time.time())
    challenge_id = secrets.token_urlsafe(24)
    otp = str(secrets.randbelow(900000) + 100000)
    otp_hash = make_login_otp_hash(email, challenge_id, otp)

    try:
        users_table.update_item(
            Key={"email": email},
            UpdateExpression=(
                "SET login_otp_hash = :hash, "
                "login_otp_expires_at = :expires, "
                "login_otp_attempts = :attempts, "
                "login_otp_last_sent_at = :sent, "
                "login_otp_challenge_id = :challenge"
            ),
            ConditionExpression=(
                "attribute_not_exists(login_otp_last_sent_at) "
                "OR login_otp_last_sent_at <= :cooldown"
            ),
            ExpressionAttributeValues={
                ":hash": otp_hash,
                ":expires": now + 300,
                ":attempts": 0,
                ":sent": now,
                ":challenge": challenge_id,
                ":cooldown": now - 60
            }
        )

        send_email(
            email,
            "Your TravelGo login verification code",
            (
                f"Your TravelGo login OTP is: {otp}\n\n"
                "This code expires in 5 minutes. "
                "Do not share this code with anyone.\n\n"
                "If you did not attempt to log in, you can ignore this email."
            )
        )

    except Exception as error:
        clear_login_otp(email, challenge_id)

        if error.__class__.__name__ == "ConditionalCheckFailedException":
            return jsonify({
                "message": "Please wait one minute before requesting another login code."
            }), 429

        app.logger.exception("Unable to start login MFA challenge.")
        return jsonify({
            "message": "Unable to send the verification code. Please try again later."
        }), 503

    csrf_token = session.get("csrf_token")
    session.clear()

    if csrf_token:
        session["csrf_token"] = csrf_token

    session["pending_mfa_email"] = email
    session["pending_mfa_challenge"] = challenge_id

    return jsonify({
        "message": "A verification code has been sent to your registered email.",
        "otp_required": True
    }), 200


@app.route("/verify-login-otp", methods=["POST"])
def verify_login_otp():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    email = session.get("pending_mfa_email")
    challenge_id = session.get("pending_mfa_challenge")
    otp = data.get("otp")

    if not email or not challenge_id:
        return jsonify({
            "message": "Your login verification session has expired. Please sign in again."
        }), 401

    if not isinstance(otp, str) or not re.fullmatch(r"\d{6}", otp):
        return jsonify({"message": "Enter the six-digit verification code."}), 400

    try:
        response = users_table.get_item(Key={"email": email})
        user = response.get("Item")

        if (
            not user
            or user.get("login_otp_challenge_id") != challenge_id
            or int(user.get("login_otp_expires_at", 0)) <= int(time.time())
            or int(user.get("login_otp_attempts", 0)) >= 5
        ):
            session.clear()
            return jsonify({
                "message": "The verification code has expired or is no longer valid. Please sign in again."
            }), 401

        submitted_hash = make_login_otp_hash(email, challenge_id, otp)
        stored_hash = user.get("login_otp_hash", "")

        if not hmac.compare_digest(submitted_hash, stored_hash):
            users_table.update_item(
                Key={"email": email},
                UpdateExpression="ADD login_otp_attempts :one",
                ConditionExpression=(
                    "login_otp_challenge_id = :challenge "
                    "AND login_otp_attempts < :maximum "
                    "AND login_otp_expires_at > :now"
                ),
                ExpressionAttributeValues={
                    ":one": 1,
                    ":challenge": challenge_id,
                    ":maximum": 5,
                    ":now": int(time.time())
                }
            )

            return jsonify({
                "message": "Incorrect verification code. Please try again."
            }), 401

        users_table.update_item(
            Key={"email": email},
            UpdateExpression=(
                "REMOVE login_otp_hash, login_otp_expires_at, "
                "login_otp_attempts, login_otp_last_sent_at, "
                "login_otp_challenge_id"
            ),
            ConditionExpression=(
                "login_otp_challenge_id = :challenge "
                "AND login_otp_hash = :hash "
                "AND login_otp_expires_at > :now "
                "AND login_otp_attempts < :maximum"
            ),
            ExpressionAttributeValues={
                ":challenge": challenge_id,
                ":hash": stored_hash,
                ":now": int(time.time()),
                ":maximum": 5
            }
        )

        session.clear()
        session["user_email"] = user["email"]
        session["user_name"] = user["name"]
        session["is_admin"] = user.get("is_admin") is True
        session.permanent = True

        return jsonify({
            "message": "Login verified successfully!",
            "redirect": url_for("dashboard")
        }), 200

    except Exception:
        app.logger.exception("Login OTP verification failed.")
        return jsonify({
            "message": "Unable to verify the code right now. Please try again."
        }), 503


@app.route("/resend-login-otp", methods=["POST"])
def resend_login_otp():
    email = session.get("pending_mfa_email")
    challenge_id = session.get("pending_mfa_challenge")

    if not email or not challenge_id:
        return jsonify({
            "message": "Your verification session has expired. Please sign in again."
        }), 401

    now = int(time.time())
    otp = str(secrets.randbelow(900000) + 100000)
    otp_hash = make_login_otp_hash(email, challenge_id, otp)

    try:
        users_table.update_item(
            Key={"email": email},
            UpdateExpression=(
                "SET login_otp_hash = :hash, "
                "login_otp_expires_at = :expires, "
                "login_otp_attempts = :attempts, "
                "login_otp_last_sent_at = :sent"
            ),
            ConditionExpression=(
                "login_otp_challenge_id = :challenge "
                "AND login_otp_last_sent_at <= :cooldown "
                "AND login_otp_expires_at > :now"
            ),
            ExpressionAttributeValues={
                ":hash": otp_hash,
                ":expires": now + 300,
                ":attempts": 0,
                ":sent": now,
                ":challenge": challenge_id,
                ":cooldown": now - 60,
                ":now": now
            }
        )

        send_email(
            email,
            "Your new TravelGo login verification code",
            (
                f"Your new TravelGo login OTP is: {otp}\n\n"
                "This code expires in 5 minutes. "
                "Your previous code is no longer valid.\n\n"
                "Do not share this code with anyone."
            )
        )

        return jsonify({
            "message": "A new verification code has been sent."
        }), 200

    except Exception as error:
        if error.__class__.__name__ == "ConditionalCheckFailedException":
            return jsonify({
                "message": "Please wait one minute before requesting another code."
            }), 429

        app.logger.exception("Unable to resend login OTP.")
        return jsonify({
            "message": "Unable to resend the verification code right now."
        }), 503


@app.route("/dashboard")
def dashboard():
    if "user_email" not in session:
        return redirect(url_for("login"))

    return render_template(
        "dashboard.html",
        name=session["user_name"]
    )


@app.route("/booking")
def booking():
    if "user_email" not in session:
        return redirect(url_for("login"))

    return render_template(
        "booking.html",
        name=session["user_name"]
    )


@app.route("/book", methods=["POST"])
def save_booking():
    if "user_email" not in session:
        return jsonify({"message": "Please log in first."}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    booking_type = data.get("booking_type")
    source = data.get("source")
    destination = data.get("destination")
    travel_date = data.get("travel_date")

    if not all(
        isinstance(value, str)
        for value in (booking_type, source, destination, travel_date)
    ):
        return jsonify({"message": "Invalid booking details."}), 400

    booking_type = booking_type.strip()
    source = source.strip()
    destination = destination.strip()
    travel_date = travel_date.strip()

    if len(source) > 100 or len(destination) > 100:
        return jsonify({
            "message": "Source and destination cannot exceed 100 characters."
        }), 400

    if booking_type not in ["Flight", "Train", "Bus", "Hotel"]:
        return jsonify({"message": "Invalid booking type."}), 400

    if not source or not destination or not travel_date:
        return jsonify({"message": "All fields are required."}), 400

    if source.casefold() == destination.casefold():
        return jsonify({"message": "Source and destination must differ."}), 400

    try:
        from datetime import date
        selected_date = date.fromisoformat(travel_date)

        if selected_date < date.today():
            return jsonify({
                "message": "Travel date cannot be in the past."
            }), 400

    except ValueError:
        return jsonify({"message": "Invalid travel date."}), 400

    try:
        passengers_value = data.get("passengers")

        if isinstance(passengers_value, bool):
            raise ValueError

        passengers = int(passengers_value)

    except (ValueError, TypeError):
        return jsonify({"message": "Invalid passenger count."}), 400

    if passengers < 1 or passengers > 10:
        return jsonify({
            "message": "Passengers must be between 1 and 10."
        }), 400

    passenger_details = data.get("passenger_details")

    if (
        not isinstance(passenger_details, list)
        or len(passenger_details) != passengers
    ):
        return jsonify({
            "message": "Please provide details for every passenger."
        }), 400

    validated_passengers = []
    allowed_genders = ["Male", "Female", "Other", "Prefer not to say"]

    for passenger in passenger_details:
        if not isinstance(passenger, dict):
            return jsonify({"message": "Invalid passenger details."}), 400

        name = passenger.get("name")
        age_value = passenger.get("age")
        gender = passenger.get("gender")
        email = passenger.get("email")

        if not isinstance(name, str) or not isinstance(gender, str):
            return jsonify({
                "message": "Passenger name and gender are required."
            }), 400

        if not isinstance(email, str):
            return jsonify({
                "message": "Invalid passenger email address."
            }), 400

        name = name.strip()
        gender = gender.strip()
        email = email.strip().lower()

        if email and (
            len(email) > 254
            or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        ):
            return jsonify({
                "message": "Please enter a valid passenger email address."
            }), 400

        if not name or len(name) > 100:
            return jsonify({
                "message": "Passenger names must be between 1 and 100 characters."
            }), 400

        if gender not in allowed_genders:
            return jsonify({"message": "Invalid passenger gender."}), 400

        if isinstance(age_value, bool):
            return jsonify({"message": "Invalid passenger age."}), 400

        try:
            age = int(age_value)
        except (ValueError, TypeError):
            return jsonify({"message": "Invalid passenger age."}), 400

        if age < 1 or age > 120:
            return jsonify({
                "message": "Passenger age must be between 1 and 120."
            }), 400

        validated_passengers.append({
            "name": name,
            "age": age,
            "gender": gender,
            "email": email
        })

    # Recalculate transport fares on the server.
    # Never accept a fare or total amount supplied by the browser.
    fare_details = None
    total_amount = None
    currency = None

    if booking_type in ["Flight", "Train", "Bus"]:
        try:
            coupon_code = data.get("coupon_code", "")
            if not isinstance(coupon_code, str):
                return jsonify({"message": "Invalid coupon code."}), 400

            fare = get_demo_fare(
                booking_type,
                source,
                destination,
                passengers
            )
            fare = apply_demo_coupon(fare, coupon_code)

            # All monetary values returned by calculate_demo_fare
            # are whole-rupee integers, safe for DynamoDB.
            fare_details = {
                "currency": fare["currency"],
                "distance_km": fare["distance_km"],
                "distance_method": fare["distance_method"],
                "fare_per_ticket": fare["fare_per_ticket"],
                "passengers": fare["passengers"],
                "subtotal": fare["subtotal"],
                "coupon_code": fare["coupon_code"],
                "discount_percent": fare["discount_percent"],
                "discount_amount": fare["discount_amount"],
                "discounted_subtotal": fare["discounted_subtotal"],
                "tax_rate_percent": fare["tax_rate_percent"],
                "tax": fare["tax"],
                "service_fee": fare["service_fee"],
                "total": fare["total"],
                "pricing_notice": fare["pricing_notice"]
            }

            total_amount = fare["total"]
            currency = fare["currency"]

        except ValueError as error:
            return jsonify({"message": str(error)}), 400

        except Exception:
            app.logger.exception("Booking fare calculation failed.")
            return jsonify({
                "message": "Unable to calculate the fare. Please try again."
            }), 503

    hotel_details = None

    if booking_type == "Hotel":
        hotel_id = data.get("hotel_id")
        room_type = data.get("room_type")
        check_in = data.get("check_in")
        check_out = data.get("check_out")
        rooms_value = data.get("rooms")

        if not all(isinstance(value, str) for value in (
            hotel_id, room_type, check_in, check_out
        )):
            return jsonify({"message": "Invalid hotel booking details."}), 400

        hotel_id = hotel_id.strip()
        room_type = room_type.strip()
        hotel = HOTEL_CATALOG.get(hotel_id)

        if not hotel:
            return jsonify({"message": "Please select a valid hotel."}), 400

        if room_type not in hotel["rooms"]:
            return jsonify({"message": "Please select a valid room category."}), 400

        try:
            check_in_date = date.fromisoformat(check_in.strip())
            check_out_date = date.fromisoformat(check_out.strip())
        except ValueError:
            return jsonify({"message": "Invalid hotel dates."}), 400

        if check_in_date != selected_date:
            return jsonify({"message": "Check-in must match the travel date."}), 400

        if check_out_date <= check_in_date:
            return jsonify({"message": "Check-out must be after check-in."}), 400

        nights = (check_out_date - check_in_date).days

        if nights > 30:
            return jsonify({"message": "Hotel stays cannot exceed 30 nights."}), 400

        if isinstance(rooms_value, bool):
            return jsonify({"message": "Invalid room quantity."}), 400

        try:
            if isinstance(rooms_value, int):
                rooms = rooms_value
            elif isinstance(rooms_value, str) and rooms_value.isdigit():
                rooms = int(rooms_value)
            else:
                raise ValueError
        except ValueError:
            return jsonify({"message": "Invalid room quantity."}), 400

        if rooms < 1 or rooms > 5:
            return jsonify({"message": "Choose between 1 and 5 rooms."}), 400

        if passengers > rooms * 4:
            return jsonify({"message": "Maximum 4 guests per room."}), 400

        price_per_room = hotel["rooms"][room_type]
        room_subtotal = price_per_room * rooms * nights
        tax = round(room_subtotal * 0.05)
        service_fee = 49
        total_amount = room_subtotal + tax + service_fee
        currency = "INR"

        hotel_details = {
            "hotel_id": hotel_id,
            "hotel_name": hotel["name"],
            "hotel_location": destination,
            "room_type": room_type,
            "check_in": check_in.strip(),
            "check_out": check_out.strip(),
            "nights": nights,
            "rooms": rooms,
            "hotel_pricing_details": {
                "price_per_room_per_night": price_per_room,
                "rooms": rooms,
                "nights": nights,
                "room_subtotal": room_subtotal,
                "tax_rate_percent": 5,
                "tax": tax,
                "service_fee": service_fee,
                "total": total_amount,
                "currency": currency,
                "pricing_notice": "Illustrative demonstration pricing only."
            }
        }

    booking_id = str(uuid.uuid4())

    booking_item = {
        "user_email": session["user_email"],
        "booking_id": booking_id,
        "booking_type": booking_type,
        "source": source,
        "destination": destination,
        "travel_date": travel_date,
        "passengers": passengers,
        "passenger_details": validated_passengers,
        "coupon_code": (
            fare_details.get("coupon_code", "")
            if fare_details else ""
        ),
        "status": "Pending",
        "payment_status": (
            "Unpaid" if booking_type in ["Flight", "Train", "Bus", "Hotel"]
            else "NotAvailable"
        )
    }

    if hotel_details is not None:
        booking_item.update(hotel_details)
        booking_item["total_amount"] = total_amount
        booking_item["currency"] = currency

    if fare_details is not None:
        booking_item["fare_details"] = fare_details
        booking_item["total_amount"] = total_amount
        booking_item["currency"] = currency

    try:
        bookings_table.put_item(
            Item=booking_item,
            ConditionExpression="attribute_not_exists(booking_id)"
        )

        send_notification(
            session["user_email"],
            "TravelGo - Booking Request Received",
            (
                "Your booking request has been saved.\n\n"
                f"Booking ID: {booking_id}\n"
                f"Type: {booking_type}\n"
                f"From: {source}\n"
                f"To: {destination}\n"
                f"Travel Date: {travel_date}\n"
                f"Passengers: {passengers}\n"
                "Booking Status: Pending\n"
                + (
                    f"Payment Status: Unpaid\n"
                    f"Estimated Amount: INR {total_amount}\n"
                    "Complete the demo payment step to confirm this request.\n"
                    if total_amount is not None
                    else
                    "Payment is not available for this booking type.\n"
                )
                + "\nThis is a TravelGo project booking request."
            )
        )

        return jsonify({
            "message": (
                "Booking request saved. Continue to demo payment."
                if total_amount is not None
                else
                "Booking request saved successfully."
            ),
            "booking_id": booking_id,
            "payment_required": total_amount is not None,
            "total_amount": total_amount,
            "currency": currency
        }), 201

    except Exception:
        app.logger.exception("Booking save failed.")
        return jsonify({
            "message": "Unable to save booking. Please try again."
        }), 500


@app.route("/demo-payment/<booking_id>")
def demo_payment(booking_id):
    if "user_email" not in session:
        return redirect(url_for("login"))

    try:
        booking_id = str(uuid.UUID(booking_id))
    except (ValueError, AttributeError):
        return "Invalid booking reference.", 400

    try:
        response = bookings_table.get_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            }
        )

        booking = response.get("Item")

        if not booking:
            return "Booking not found.", 404

        if booking.get("payment_status") == "DemoPaid":
            return redirect(url_for(
                "booking_confirmation",
                booking_id=booking_id
            ))

        if (
            booking.get("status") != "Pending"
            or booking.get("payment_status") != "Unpaid"
            or not isinstance(booking.get("total_amount"), (int, Decimal))
        ):
            return "This booking is not eligible for demo payment.", 409

        return render_template(
            "demo_payment.html",
            booking=booking
        )

    except Exception:
        app.logger.exception("Demo-payment page retrieval failed.")
        return "Unable to load the payment page.", 500


@app.route("/process-demo-payment", methods=["POST"])
def process_demo_payment():
    if "user_email" not in session:
        return jsonify({"message": "Please log in first."}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    booking_id = data.get("booking_id")
    payment_action = data.get("action")

    if not isinstance(booking_id, str):
        return jsonify({"message": "Invalid booking reference."}), 400

    try:
        booking_id = str(uuid.UUID(booking_id.strip()))
    except (ValueError, AttributeError):
        return jsonify({"message": "Invalid booking reference."}), 400

    if payment_action != "success":
        return jsonify({
            "message": "Demo payment was not completed. Your booking remains unpaid."
        }), 200

    payment_reference = "TGDEMO-" + secrets.token_hex(8).upper()
    paid_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    try:
        result = bookings_table.update_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            },
            UpdateExpression=(
                "SET #status = :confirmed, "
                "payment_status = :paid, "
                "payment_reference = :reference, "
                "paid_at = :paid_at"
            ),
            ConditionExpression=(
                "attribute_exists(booking_id) "
                "AND #status = :pending "
                "AND payment_status = :unpaid"
            ),
            ExpressionAttributeNames={
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":confirmed": "Confirmed",
                ":paid": "DemoPaid",
                ":reference": payment_reference,
                ":paid_at": paid_at,
                ":pending": "Pending",
                ":unpaid": "Unpaid"
            },
            ReturnValues="ALL_NEW"
        )

        booking = result["Attributes"]

    except Exception as error:
        from botocore.exceptions import ClientError

        if (
            isinstance(error, ClientError)
            and error.response["Error"]["Code"]
            == "ConditionalCheckFailedException"
        ):
            return jsonify({
                "message": (
                    "This booking is already paid, cancelled, "
                    "or no longer available for payment."
                )
            }), 409

        app.logger.exception("Demo payment processing failed.")
        return jsonify({
            "message": "Unable to process demo payment. Please try again."
        }), 500

    # Payment is now recorded. Email failures must not undo confirmation.
    pdf_bytes = create_booking_pdf(booking)

    recipients = {session["user_email"].strip().lower()}

    for passenger in booking.get("passenger_details", []):
        email = passenger.get("email", "").strip().lower()
        if email:
            recipients.add(email)

    delivery_results = {}

    for recipient in sorted(recipients):
        try:
            send_email(
                recipient,
                "TravelGo - Demo Booking Confirmation",
                (
                    (
                        "Your TravelGo hotel booking has been confirmed.\n\n"
                        f"Booking reference: {booking_id}\n"
                        f"Hotel: {booking.get('hotel_name')}\n"
                        f"Location: {booking.get('hotel_location')}\n"
                        f"Room category: {booking.get('room_type')}\n"
                        f"Check-in: {booking.get('check_in')}\n"
                        f"Check-out: {booking.get('check_out')}\n"
                        f"Rooms: {booking.get('rooms')}\n"
                        f"Guests: {booking.get('passengers')}\n"
                        f"Amount: INR {booking.get('total_amount')}\n\n"
                    )
                    if booking.get("booking_type") == "Hotel"
                    else (
                        "Your TravelGo demo booking has been confirmed.\n\n"
                        f"Booking reference: {booking_id}\n"
                        f"Route: {booking.get('source')} to "
                        f"{booking.get('destination')}\n"
                        f"Travel date: {booking.get('travel_date')}\n"
                        f"Amount: INR {booking.get('total_amount')}\n\n"
                    )
                )
                + (
                    "Your PDF confirmation is attached.\n\n"
                    "This is a simulated demo payment. No money was "
                    "charged and this document is not valid for travel."
                ),
                attachment_bytes=pdf_bytes,
                attachment_name=f"TravelGo-{booking_id}.pdf"
            )
            delivery_results[recipient] = "Sent"

        except Exception:
            app.logger.exception(
                "Booking confirmation email delivery failed."
            )
            delivery_results[recipient] = "Failed"

    if all(value == "Sent" for value in delivery_results.values()):
        email_status = "Sent"
    elif any(value == "Sent" for value in delivery_results.values()):
        email_status = "Partial"
    else:
        email_status = "Failed"

    try:
        bookings_table.update_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            },
            UpdateExpression=(
                "SET email_delivery_status = :email_status, "
                "email_delivery_results = :results"
            ),
            ExpressionAttributeValues={
                ":email_status": email_status,
                ":results": delivery_results
            }
        )
    except Exception:
        app.logger.exception("Email delivery status could not be saved.")

    return jsonify({
        "message": (
            "Demo payment successful. Your booking is confirmed."
        ),
        "booking_id": booking_id,
        "payment_reference": payment_reference,
        "email_status": email_status,
        "confirmation_url": url_for(
            "booking_confirmation",
            booking_id=booking_id
        )
    }), 200


@app.route("/booking-confirmation/<booking_id>")
def booking_confirmation(booking_id):
    if "user_email" not in session:
        return redirect(url_for("login"))

    try:
        booking_id = str(uuid.UUID(booking_id))
    except (ValueError, AttributeError):
        return "Invalid booking reference.", 400

    try:
        response = bookings_table.get_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            }
        )

        booking = response.get("Item")

        if not booking:
            return "Booking not found.", 404

        if booking.get("payment_status") != "DemoPaid":
            return "A paid booking is required to download this document.", 403

        pdf_bytes = create_booking_pdf(booking)

        return send_file(
            BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"TravelGo-{booking_id}.pdf"
        )

    except Exception:
        app.logger.exception("Booking PDF download failed.")
        return "Unable to generate the confirmation PDF.", 500


@app.route("/my-bookings")
def my_bookings():
    if "user_email" not in session:
        return redirect(url_for("login"))

    from boto3.dynamodb.conditions import Key

    try:
        response = bookings_table.query(
            KeyConditionExpression=Key("user_email").eq(
                session["user_email"]
            )
        )

        bookings = response.get("Items", [])

        bookings.sort(
            key=lambda booking: booking.get("travel_date", ""),
            reverse=False
        )

        return render_template(
            "my_bookings.html",
            name=session["user_name"],
            bookings=bookings
        )

    except Exception as error:
        app.logger.exception("Booking history retrieval failed.")
        return "Unable to load booking history.", 500



@app.route("/cancel-booking", methods=["POST"])
def cancel_booking():
    if "user_email" not in session:
        return jsonify({"message": "Please log in first."}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request data."}), 400

    booking_id = data.get("booking_id")

    if not isinstance(booking_id, str):
        return jsonify({"message": "Invalid booking ID."}), 400

    try:
        booking_id = str(uuid.UUID(booking_id.strip()))
    except (ValueError, AttributeError):
        return jsonify({"message": "Invalid booking ID."}), 400

    try:
        bookings_table.update_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            },
            UpdateExpression="SET #status = :cancelled",
            ConditionExpression=(
                "attribute_exists(booking_id) AND #status <> :cancelled"
            ),
            ExpressionAttributeNames={
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":cancelled": "Cancelled"
            }
        )

        send_notification(
            session["user_email"],
            "TravelGo - Booking Cancellation",
            (
                "Your booking has been cancelled successfully.\n\n"
                f"Booking ID: {booking_id}\n"
                "Status: Cancelled"
            )
        )

        return jsonify({
            "message": "Booking cancelled successfully!"
        }), 200

    except Exception as error:
        from botocore.exceptions import ClientError

        if isinstance(error, ClientError):
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return jsonify({
                    "message": "Booking not found or already cancelled."
                }), 400

        app.logger.exception("Booking cancellation failed.")
        return jsonify({
            "message": "Unable to cancel booking. Please try again."
        }), 500


@app.route("/submit-review", methods=["POST"])
def submit_review():
    if "user_email" not in session:
        flash("Please sign in before submitting a review.", "error")
        return redirect(url_for("login"))

    booking_id = request.form.get("booking_id", "").strip()
    rating_text = request.form.get("rating", "").strip()
    review_text = request.form.get("review_text", "").strip()

    try:
        booking_id = str(uuid.UUID(booking_id))
    except (ValueError, AttributeError):
        flash("Invalid booking reference.", "error")
        return redirect(url_for("my_bookings"))

    if rating_text not in {"1", "2", "3", "4", "5"}:
        flash("Please select a rating from 1 to 5.", "error")
        return redirect(url_for("my_bookings"))

    if not review_text or len(review_text) > 1000:
        flash("Your review must contain 1 to 1000 characters.", "error")
        return redirect(url_for("my_bookings"))

    try:
        bookings_table.update_item(
            Key={
                "user_email": session["user_email"],
                "booking_id": booking_id
            },
            UpdateExpression=(
                "SET review_rating = :rating, "
                "review_text = :review, "
                "review_submitted_at = :submitted"
            ),
            ConditionExpression=(
                "attribute_exists(booking_id) "
                "AND payment_status = :paid "
                "AND attribute_not_exists(review_rating)"
            ),
            ExpressionAttributeValues={
                ":rating": int(rating_text),
                ":review": review_text,
                ":submitted": datetime.now(timezone.utc).isoformat(),
                ":paid": "DemoPaid"
            }
        )

        flash("Thank you. Your review has been saved.", "success")

    except Exception as error:
        from botocore.exceptions import ClientError

        if isinstance(error, ClientError):
            code = error.response.get("Error", {}).get("Code")
            if code == "ConditionalCheckFailedException":
                flash(
                    "This booking is not eligible for another review.",
                    "error"
                )
                return redirect(url_for("my_bookings"))

        app.logger.exception("Review submission failed.")
        flash("Unable to save your review. Please try again.", "error")

    return redirect(url_for("my_bookings"))


@app.route("/support", methods=["GET", "POST"])
def support():
    if request.method == "GET":
        return render_template("support.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    if "user_email" in session:
        email = session["user_email"]

    if not name or len(name) > 100:
        flash("Please enter a valid name.", "error")
        return redirect(url_for("support"))

    if (
        not isinstance(email, str)
        or len(email) > 254
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    ):
        flash("Please enter a valid email address.", "error")
        return redirect(url_for("support"))

    if (
        not subject
        or len(subject) > 100
        or any(character in subject for character in "\r\n")
    ):
        flash("Please enter a valid subject.", "error")
        return redirect(url_for("support"))

    if not message or len(message) > 3000:
        flash("Your message must contain 1 to 3000 characters.", "error")
        return redirect(url_for("support"))

    last_support = session.get("last_support_submission", 0)
    if time.time() - last_support < 60:
        flash("Please wait a minute before sending another request.", "error")
        return redirect(url_for("support"))

    recipient = os.environ.get("TRAVELGO_EMAIL")
    if not recipient:
        app.logger.error("TravelGo support recipient is not configured.")
        flash("Support email is temporarily unavailable.", "error")
        return redirect(url_for("support"))

    email_body = (
        "New TravelGo support request\n\n"
        f"Name: {name}\n"
        f"Contact email: {email}\n"
        f"Logged-in account: {session.get('user_email', 'Guest')}\n\n"
        "Message:\n"
        f"{message}\n"
    )

    try:
        send_email(
            recipient,
            f"TravelGo Support: {subject}",
            email_body
        )
        session["last_support_submission"] = time.time()
        flash("Your message has been sent to TravelGo support.", "success")

    except Exception:
        app.logger.exception("TravelGo support email failed.")
        flash(
            "We could not send your message. Please try again later.",
            "error"
        )

    return redirect(url_for("support"))




def admin_required():
    if "user_email" not in session:
        return redirect(url_for("login"))

    if session.get("is_admin") is not True:
        return "Access denied. Administrator privileges required.", 403

    return None


def get_admin_analytics(date_range="all"):
    """Calculate dashboard statistics for the selected travel-date range."""
    from decimal import Decimal
    from collections import Counter
    from datetime import datetime, date, timedelta

    today = date.today()

    range_options = {
        "7": "Last 7 days",
        "30": "Last 30 days",
        "90": "Last 90 days",
        "year": "This year",
        "all": "All time"
    }

    if date_range not in range_options:
        date_range = "all"

    start_date = None

    if date_range in ("7", "30", "90"):
        start_date = today - timedelta(days=int(date_range) - 1)
    elif date_range == "year":
        start_date = date(today.year, 1, 1)

    bookings = []
    scan_args = {}

    try:
        while True:
            response = bookings_table.scan(**scan_args)
            bookings.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")
            if not last_key:
                break

            scan_args["ExclusiveStartKey"] = last_key

        filtered_bookings = []

        for item in bookings:
            travel_date = item.get("travel_date")

            if date_range == "all":
                filtered_bookings.append(item)
                continue

            if not travel_date:
                continue

            try:
                parsed_date = datetime.strptime(
                    str(travel_date)[:10], "%Y-%m-%d"
                ).date()
            except ValueError:
                continue

            if start_date <= parsed_date <= today:
                filtered_bookings.append(item)

        statuses = Counter(
            str(item.get("status") or "Unknown")
            for item in filtered_bookings
        )

        transport_types = Counter(
            str(item.get("booking_type") or "Other").title()
            for item in filtered_bookings
        )

        monthly_travel = Counter()

        for item in filtered_bookings:
            travel_date = item.get("travel_date")

            if not travel_date:
                continue

            try:
                parsed_date = datetime.strptime(
                    str(travel_date)[:10], "%Y-%m-%d"
                )
                month_label = parsed_date.strftime("%b %Y")
                monthly_travel[month_label] += 1
            except ValueError:
                continue

        monthly_labels = sorted(
            monthly_travel,
            key=lambda value: datetime.strptime(value, "%b %Y")
        )

        paid_bookings = [
            item for item in filtered_bookings
            if item.get("payment_status") == "DemoPaid"
        ]

        revenue = sum(
            (
                Decimal(str(item.get("total_amount", 0) or 0))
                for item in paid_bookings
            ),
            Decimal("0")
        )

        customers = {
            item.get("user_email")
            for item in filtered_bookings
            if item.get("user_email")
        }

        return {
            "total_bookings": len(filtered_bookings),
            "confirmed": statuses.get("Confirmed", 0),
            "pending": statuses.get("Pending", 0),
            "cancelled": statuses.get("Cancelled", 0),
            "demo_paid": len(paid_bookings),
            "customers_with_bookings": len(customers),
            "demo_revenue": f"{revenue:,.2f}",
            "selected_range": date_range,
            "range_options": range_options,
            "status_chart": {
                "chartType": "pie",
                "nameKey": "status",
                "valueKey": "count",
                "series": [{"dataKey": "count"}],
                "data": [
                    {"status": name, "count": count}
                    for name, count in sorted(statuses.items())
                ]
            },
            "transport_chart": {
                "chartType": "bar",
                "xKey": "transport",
                "series": [
                    {"dataKey": "count", "label": "Bookings"}
                ],
                "data": [
                    {"transport": name, "count": count}
                    for name, count in sorted(transport_types.items())
                ]
            },
            "monthly_chart": {
                "chartType": "bar",
                "xKey": "month",
                "series": [
                    {"dataKey": "count", "label": "Travel bookings"}
                ],
                "data": [
                    {"month": month, "count": monthly_travel[month]}
                    for month in monthly_labels
                ]
            }
        }, None

    except Exception:
        app.logger.exception("Admin booking analytics failed.")
        return None, "Analytics are temporarily unavailable."


@app.route("/admin")
def admin_dashboard():
    access_error = admin_required()
    if access_error:
        return access_error

    date_range = request.args.get("range", "all")
    analytics, analytics_error = get_admin_analytics(date_range)

    return render_template(
        "admin.html",
        admin_name=session.get("user_name", "Administrator"),
        customer=None,
        bookings=[],
        search_email="",
        search_error=None,
        analytics=analytics,
        analytics_error=analytics_error
    )


@app.route("/admin/customer")
def admin_customer_lookup():
    access_error = admin_required()
    if access_error:
        return access_error

    email = request.args.get("email", "").strip().lower()

    if (
        not email
        or len(email) > 254
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    ):
        return render_template(
            "admin.html",
            admin_name=session.get("user_name", "Administrator"),
            customer=None,
            bookings=[],
            search_email=email,
            search_error="Enter a valid customer email address."
        )

    try:
        user_response = users_table.get_item(
            Key={"email": email}
        )
        user = user_response.get("Item")

        if not user:
            return render_template(
                "admin.html",
                admin_name=session.get("user_name", "Administrator"),
                customer=None,
                bookings=[],
                search_email=email,
                search_error="No TravelGo account was found for this email."
            )

        from boto3.dynamodb.conditions import Key

        bookings = []
        query_args = {
            "KeyConditionExpression": Key("user_email").eq(email)
        }

        while True:
            response = bookings_table.query(**query_args)
            bookings.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")
            if not last_key:
                break

            query_args["ExclusiveStartKey"] = last_key

        bookings.sort(
            key=lambda item: item.get("travel_date", ""),
            reverse=False
        )

        customer = {
            "name": user.get("name", "Not available"),
            "email": user.get("email", email)
        }

        return render_template(
            "admin.html",
            admin_name=session.get("user_name", "Administrator"),
            customer=customer,
            bookings=bookings,
            search_email=email,
            search_error=None
        )

    except Exception:
        app.logger.exception("Admin customer lookup failed.")
        return render_template(
            "admin.html",
            admin_name=session.get("user_name", "Administrator"),
            customer=None,
            bookings=[],
            search_email=email,
            search_error="Unable to retrieve customer information right now."
        ), 500


@app.route("/admin/export")
def admin_export_csv():
    """Download administrator booking records as a date-filtered CSV."""
    access_error = admin_required()
    if access_error:
        return access_error

    import csv
    import io
    from datetime import date, datetime, timedelta
    from flask import Response

    date_range = request.args.get("range", "all")

    if date_range not in ("7", "30", "90", "year", "all"):
        date_range = "all"

    today = date.today()
    start_date = None

    if date_range in ("7", "30", "90"):
        start_date = today - timedelta(days=int(date_range) - 1)
    elif date_range == "year":
        start_date = date(today.year, 1, 1)

    try:
        bookings = []
        scan_args = {}

        while True:
            response = bookings_table.scan(**scan_args)
            bookings.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")
            if not last_key:
                break

            scan_args["ExclusiveStartKey"] = last_key

        if date_range != "all":
            filtered = []

            for item in bookings:
                travel_date = item.get("travel_date")

                if not travel_date:
                    continue

                try:
                    parsed_date = datetime.strptime(
                        str(travel_date)[:10], "%Y-%m-%d"
                    ).date()
                except ValueError:
                    continue

                if start_date <= parsed_date <= today:
                    filtered.append(item)

            bookings = filtered

        bookings.sort(
            key=lambda item: str(item.get("travel_date") or "")
        )

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Booking ID",
            "Customer Email",
            "Transport Type",
            "Source",
            "Destination",
            "Travel Date",
            "Passengers",
            "Booking Status",
            "Payment Status",
            "Total Amount (INR)"
        ])

        def safe_text(value):
            value = str(value or "")
            if value.startswith(("=", "+", "-", "@", "\t", "\r")):
                return "'" + value
            return value

        for item in bookings:
            raw_date = str(item.get("travel_date") or "")
            try:
                formatted_date = datetime.strptime(
                    raw_date[:10], "%Y-%m-%d"
                ).strftime("%d-%b-%Y")
            except ValueError:
                formatted_date = raw_date or "Not recorded"

            payment_status = item.get("payment_status") or "Unpaid"
            total_amount = item.get("total_amount")

            writer.writerow([
                safe_text(item.get("booking_id")),
                safe_text(item.get("user_email")),
                safe_text(item.get("booking_type")),
                safe_text(item.get("source")),
                safe_text(item.get("destination")),
                safe_text(formatted_date),
                safe_text(item.get("passengers")),
                safe_text(item.get("status")),
                safe_text(payment_status),
                str(total_amount) if total_amount is not None else "Not recorded"
            ])

        csv_content = "\ufeff" + output.getvalue()

        response = Response(
            csv_content,
            mimetype="text/csv; charset=utf-8"
        )
        response.headers["Content-Disposition"] = (
            f'attachment; filename="TravelGo-Bookings-{date_range}.csv"'
        )
        response.headers["Cache-Control"] = "no-store"

        return response

    except Exception:
        app.logger.exception("Admin CSV export failed.")
        return "Unable to export booking records right now.", 500


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
