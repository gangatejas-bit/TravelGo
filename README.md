# TravelGo - AWS Cloud-Based Travel Booking Platform

TravelGo is a cloud-hosted travel booking request platform developed using Python Flask and Amazon Web Services (AWS). It supports user authentication, transport and hotel booking requests, booking management, demo payments, PDF confirmations, email notifications, reviews, customer support and administrative tools.

**Live website:** http://3.25.105.249

## 1. Project Overview

TravelGo provides a centralized platform where users can register, securely log in, submit travel booking requests, manage bookings and receive booking-related notifications.

The application uses Amazon DynamoDB for persistent data storage, Amazon SNS for user-specific notifications and Gmail SMTP for booking emails and PDF attachments.

The project is deployed on an AWS EC2 instance using Gunicorn and Nginx.

## 2. Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.11 | Backend programming |
| Flask | Web application framework |
| HTML5 | Webpage structure |
| CSS3 | Website styling |
| JavaScript | Frontend interactions |
| Amazon EC2 | Cloud hosting |
| Amazon DynamoDB | Database |
| Amazon SNS | User-specific notifications |
| AWS IAM | Access management |
| Boto3 | AWS SDK for Python |
| Gunicorn | Application server |
| Nginx | Reverse proxy |
| ReportLab | PDF confirmation generation |
| Gmail SMTP | Email delivery |
| Git and GitHub | Source code management |

## 3. Main Features

### User Authentication
- User registration and login.
- Secure password hashing using Werkzeug.
- Session-based authentication.
- Login OTP verification.
- OTP resend functionality.
- CSRF protection.
- Secure logout.

### Travel Booking
- Flight booking requests.
- Train booking requests.
- Bus booking requests.
- Hotel booking requests.
- Travel date and passenger validation.
- Hotel and room selection.
- Hotel check-in and check-out dates.
- Server-side booking price calculation.
- Unique booking identification.

### Hotel Booking
- Multiple hotel options.
- Standard, Deluxe and Suite room categories.
- Room quantity selection.
- Guest count validation.
- Nightly room pricing.
- Tax and service fee calculation.
- Hotel booking confirmation documents.

### Booking Management
- View personal booking history.
- Search and filter bookings.
- View booking details.
- Cancel eligible bookings.
- Booking ownership verification.
- Booking status tracking.

### Demo Payment
- Demo payment workflow.
- Server-side payment amount validation.
- Demo payment reference generation.
- Payment status tracking.
- Booking confirmation after demo payment.

**Important:** The payment functionality is simulated. It does not process real money or connect to a payment gateway.

### PDF Confirmations
- PDF booking confirmation generation.
- Hotel and transport booking details.
- Pricing breakdown.
- Demo payment reference.
- Email delivery with PDF attachments.

Generated documents are demonstration confirmations and are not valid travel tickets or hotel reservations.

### Email and Notifications
- Booking-related email notifications.
- Booking cancellation notifications.
- PDF confirmation attachments.
- User-specific Amazon SNS notification topics.
- Gmail SMTP integration.

### Reviews and Customer Support
- Booking review submission.
- Customer support form.
- Review and support backend functionality.

### Administrator Features
- Protected administrator dashboard.
- Customer information access.
- Booking analytics.
- Booking data export in CSV format.
- Administrator-only access controls.

## 4. AWS Architecture

TravelGo uses the following deployment architecture:

1. Users access the application through a web browser.
2. Nginx receives incoming HTTP requests on port 80.
3. Nginx forwards requests to Gunicorn.
4. Gunicorn runs the Flask application on `127.0.0.1:8000`.
5. Flask communicates with DynamoDB using Boto3.
6. Flask publishes notifications through Amazon SNS.
7. Gmail SMTP handles booking emails and PDF attachments.
8. AWS IAM controls access to AWS services through the EC2 instance role.

### Architecture Diagram

```mermaid
flowchart TD
    U[User Browser]
    N[Nginx]
    G[Gunicorn]
    F[Flask Application]
    D[(Amazon DynamoDB)]
    S[Amazon SNS]
    M[Gmail SMTP]
    E[User Email]
    I[AWS IAM Role]

    U -->|HTTP| N
    N --> G
    G --> F
    F <-->|Data| D
    F -->|Notifications| S
    S --> E
    F -->|Booking Emails and PDFs| M
    M --> E
    I -.->|Permissions| F
```

### AWS Configuration

- AWS Region: `ap-southeast-2`
- Compute service: Amazon EC2
- Database service: Amazon DynamoDB
- Notification service: Amazon SNS
- Access management: AWS IAM
- Web server: Nginx
- Application server: Gunicorn

## 5. Database Design

TravelGo uses two DynamoDB tables.

### TravelGoUsers

Stores user account and authentication-related information.

### TravelGoBookings

Stores booking information, including:

- User email.
- Booking ID.
- Booking type.
- Source and destination, where applicable.
- Travel date.
- Passenger information.
- Booking status.
- Payment status.
- Hotel details, where applicable.
- Fare and pricing details, where applicable.

Booking records are associated with their respective user accounts.

## 6. Application Routes

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Homepage |
| `/estimate-fare` | POST | Fare estimation |
| `/test-db` | GET | Database connectivity check |
| `/register` | GET, POST | User registration |
| `/login` | GET, POST | User login |
| `/verify-login-otp` | POST | OTP verification |
| `/resend-login-otp` | POST | Resend login OTP |
| `/dashboard` | GET | User dashboard |
| `/booking` | GET | Booking form |
| `/book` | POST | Create booking |
| `/demo-payment/<booking_id>` | GET | Demo payment page |
| `/process-demo-payment` | POST | Process demo payment |
| `/booking-confirmation/<booking_id>` | GET | Booking confirmation |
| `/my-bookings` | GET | Booking history |
| `/cancel-booking` | POST | Cancel booking |
| `/submit-review` | POST | Submit review |
| `/support` | GET, POST | Customer support |
| `/admin` | GET | Administrator dashboard |
| `/admin/customer` | GET | Customer information |
| `/admin/export` | GET | Export booking data |
| `/logout` | POST | User logout |

## 7. Security Implementations

TravelGo includes the following security measures:

- Password hashing using Werkzeug.
- Session-based authentication.
- Login OTP verification.
- CSRF protection.
- Input validation.
- Booking ownership verification.
- Administrator access restrictions.
- HTTP-only session cookies.
- SameSite cookie configuration.
- Protected database connectivity endpoint.
- POST-only logout.
- HTTP security response headers.
- Maximum request size restrictions.
- AWS IAM role-based permissions.
- Environment-based email credentials.
- Flask secret key stored outside the public source code.

**Deployment security note:** The current public deployment uses HTTP rather than HTTPS. HTTPS should be configured before handling real user information.

## 8. Project Structure

```text
TravelGo/

 app.py
 dynamodb.py
 requirements.txt
 README.md
 .gitignore

 static/
    style.css

 templates/
     index.html
     register.html
     login.html
     dashboard.html
     booking.html
     my_bookings.html
     demo_payment.html
     admin.html
     support.html
```

The `.secret_key` file and email credentials are deployment-specific files and must not be committed to GitHub.

## 9. Installation and Deployment

### Requirements

- Python 3.11.
- Git.
- An AWS account.
- An EC2 instance.
- An appropriate EC2 IAM role.
- Configured DynamoDB tables.
- Required Amazon SNS permissions.

### Step 1: Clone the repository

```bash
git clone https://github.com/gangatejas-bit/TravelGo.git
cd TravelGo
```

### Step 2: Create a virtual environment

```bash
python3.11 -m venv venv311
source venv311/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure AWS

Configure an EC2 IAM role with the necessary permissions for:

- DynamoDB operations on `TravelGoUsers` and `TravelGoBookings`.
- SNS topic creation.
- SNS subscription management.
- SNS notification publishing.

The application uses Boto3 and the EC2 IAM role rather than hardcoded AWS access keys.

### Step 5: Configure the Flask secret key

Generate a secret:

```bash
python3.11 -c "import secrets; print(secrets.token_hex(32))"
```

Store the generated value in `.secret_key` and restrict file permissions:

```bash
chmod 600 .secret_key
```

### Step 6: Configure email credentials

Set the following environment variables in the deployment environment:

```text
TRAVELGO_EMAIL
TRAVELGO_APP_PASSWORD
```

Use a Gmail app password. Never commit these credentials to GitHub.

### Step 7: Run the application

For local development:

```bash
python app.py
```

For production, use Gunicorn managed through systemd and Nginx as a reverse proxy.

The production application listens internally on:

```text
127.0.0.1:8000
```

Nginx receives public HTTP traffic on port 80.

## 10. Testing and Verification

The following application functionality has been implemented and tested:

- User registration and login.
- OTP verification.
- Booking creation.
- Transport booking workflows.
- Hotel room selection and pricing.
- Booking history.
- Booking cancellation.
- Demo payment processing.
- PDF confirmation generation.
- Email delivery with PDF attachments.
- DynamoDB record persistence.
- Review submission.
- Customer support.
- Administrator access restrictions.
- CSV export.
- CSRF-protected operations.
- Production service availability.
- Public website accessibility.

## 11. Current Project Limitations

TravelGo is a functional travel booking request prototype.

It does not currently integrate with live airline, railway, bus or hotel booking providers.

The hotel catalogue and transport pricing are illustrative project data. Booking confirmations do not represent reservations made with actual travel operators.

The payment workflow is simulated and does not process real financial transactions.

The current public deployment uses HTTP rather than HTTPS.

## 12. Future Enhancements

- Live airline, railway and bus booking API integration.
- Real hotel inventory and reservation integration.
- Secure payment gateway integration.
- HTTPS deployment.
- Production-grade OTP delivery and account recovery.
- Advanced travel search and recommendations.
- Improved booking analytics.
- Automated deployment and monitoring.

## 13. Live Application

**Public URL:** http://3.25.105.249

## 14. Project Information

TravelGo is an AWS cloud-based travel booking platform developed as a student project.

The project demonstrates the integration of Python Flask, AWS cloud services, database management, user authentication, application security, email notifications and cloud deployment.

---

**TravelGo | AWS Cloud-Based Travel Booking Platform**
