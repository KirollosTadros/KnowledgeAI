# /// script
# requires-python = ">=3.12"
# dependencies = ["reportlab==5.1.3"]
# ///
"""Generate a large, structured, fictional employee handbook PDF for RAG testing."""
import random
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

random.seed(42)
OUT = sys.argv[1]
COMPANY = "Aurora Logistics Ltd"

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=20, spaceAfter=14)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=14, spaceBefore=12, spaceAfter=6)
BODY = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10.5, leading=15, spaceAfter=8)


class Doc(SimpleDocTemplate):
    """Adds a PDF bookmark (table of contents entry) for every H1 and H2 heading."""

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H1", "H2"):
            text = flowable.getPlainText()
            key = f"bm{id(flowable)}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=0 if flowable.style.name == "H1" else 1)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2 * cm, 1.2 * cm, f"{COMPANY} - Employee Handbook 2026 - fictional document for testing")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


story = []
P = lambda t: story.append(Paragraph(t, BODY))
h1 = lambda t: story.append(Paragraph(t, H1))
h2 = lambda t: story.append(Paragraph(t, H2))


def table(rows, widths):
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f3f7")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t)
    story.append(Spacer(1, 10))


# ---------------- Cover ----------------
story += [Spacer(1, 6 * cm), Paragraph(f"{COMPANY}", H1),
          Paragraph("Employee Handbook - Edition 2026", H2),
          Paragraph("This handbook is a fictional document generated for testing a retrieval-augmented "
                    "generation (RAG) system. All names, figures and policies are invented.", BODY),
          PageBreak()]

# ---------------- Hand-written policy chapters ----------------
CHAPTERS = {
    "1. About Aurora Logistics": {
        "1.1 Company history": [
            "Aurora Logistics Ltd was founded in 2009 in Rotterdam by Ingrid Vos and Samir Haddad with two "
            "rented trucks and a single warehouse of 1,200 square metres. The first customer was a regional "
            "flower exporter that needed overnight deliveries to Germany.",
            "In 2014 the company opened its second hub in Lyon, and in 2018 it acquired the Polish carrier "
            "Wisla Transport, adding 140 vehicles. By 2025 Aurora operated 38 offices in 14 countries and "
            "employed roughly 4,300 people.",
        ],
        "1.2 Mission and values": [
            "Our mission is to move goods across Europe on time, safely and with the lowest possible emissions. "
            "We describe our values with the acronym SAFE: Safety first, Accountability, Fairness and Efficiency.",
            "Safety first means that no delivery deadline justifies a safety risk. Any employee may stop an "
            "operation they believe is unsafe without fear of negative consequences.",
        ],
        "1.3 Organisation structure": [
            "The company is organised into four divisions: Road Freight, Warehousing, Customs Brokerage and "
            "Digital Services. Each division is led by a Division Director who reports to the Chief Operating "
            "Officer, currently Lena Marchetti.",
            "Shared functions such as Human Resources, Finance, Legal and IT serve all divisions and are "
            "located at the head office in Rotterdam.",
        ],
    },
    "2. Working Hours and Attendance": {
        "2.1 Standard working hours": [
            "The standard working week is 38 hours, normally Monday to Friday. Core hours, when all office "
            "employees should be available, are 10:00 to 15:00 local time.",
            "Warehouse and driver schedules follow the shift plans published by each site manager at least "
            "14 days in advance.",
        ],
        "2.2 Overtime": [
            "Overtime must be approved in advance by the line manager. Hours worked beyond 38 per week are paid "
            "at 125 percent of the hourly rate on weekdays, 150 percent on Saturdays and 200 percent on Sundays "
            "and public holidays.",
            "Employees may instead choose time off in lieu at the same rates, to be taken within three months.",
        ],
        "2.3 Remote work": [
            "Office employees may work remotely up to three days per week with the agreement of their manager. "
            "Remote work from another country is allowed for a maximum of 20 working days per calendar year and "
            "must be registered with HR at least 10 working days before travel.",
            "The company pays a monthly home-office allowance of 35 euros to employees who work remotely at "
            "least one day per week.",
        ],
    },
    "3. Leave and Absence": {
        "3.1 Annual leave": [
            "Full-time employees receive 26 days of paid annual leave per calendar year, plus public holidays "
            "of the country where they work. After five years of service this rises to 28 days, and after ten "
            "years to 30 days.",
            "Up to 5 unused days may be carried over to the next year and must be used before 31 March. "
            "Leave requests of more than 10 consecutive days must be submitted at least 6 weeks in advance.",
        ],
        "3.2 Sick leave": [
            "Employees who are ill must inform their manager before 09:30 on the first day of absence. A medical "
            "certificate is required from the third consecutive day of sickness.",
            "Aurora pays 100 percent of salary for the first 30 days of sick leave in a rolling 12-month period, "
            "and 70 percent for the following 60 days.",
        ],
        "3.3 Parental leave": [
            "Birth mothers receive 20 weeks of fully paid maternity leave. The second parent receives 6 weeks of "
            "fully paid parental leave, which may be taken in up to three blocks within the first year.",
            "Adoptive parents receive the same entitlements as birth parents, counted from the date the child "
            "joins the family.",
        ],
        "3.4 Special leave": [
            "Employees receive 3 days of paid leave on the death of a close family member, 1 day for their own "
            "wedding or registered partnership, and 2 days per year for moving house.",
            "Volunteering leave of 2 paid days per year is available for work with registered charities.",
        ],
    },
    "4. Pay and Benefits": {
        "4.1 Salary payment": [
            "Salaries are paid monthly on the 25th. If the 25th falls on a weekend or public holiday, payment is "
            "made on the last working day before it. Payslips are available in the Aurora People portal.",
        ],
        "4.2 Annual bonus": [
            "Eligible employees can earn an annual bonus of up to 12 percent of base salary. Half is based on "
            "company results and half on individual objectives agreed in the yearly review.",
            "The bonus is paid with the March salary. Employees who joined after 1 October are not eligible for "
            "that year's bonus.",
        ],
        "4.3 Pension and insurance": [
            "Aurora contributes 8 percent of base salary to the company pension plan; employees contribute 4 "
            "percent. Employees may add voluntary contributions of up to 10 percent.",
            "All employees are covered by group life insurance worth three times their annual base salary.",
        ],
        "4.4 Learning budget": [
            "Each employee has a personal learning budget of 1,500 euros per year for courses, certifications "
            "and conferences. Unused budget does not carry over. Requests are approved in the Learning Hub.",
        ],
    },
    "5. Travel and Expenses": {
        "5.1 Booking travel": [
            "All business travel must be booked through the corporate travel agency TravelDesk. Flights under "
            "four hours are booked in economy class; longer flights may be booked in premium economy.",
            "Train travel is preferred for journeys under five hours, in line with our emissions targets.",
        ],
        "5.2 Daily allowances": [
            "The daily meal allowance is 55 euros within the Netherlands and 70 euros abroad. Hotel costs are "
            "reimbursed up to 160 euros per night, or 220 euros per night in London, Paris and Zurich.",
        ],
        "5.3 Submitting expenses": [
            "Expense claims must be submitted within 60 days with receipts attached. Claims above 500 euros need "
            "approval from a Division Director. Reimbursements are paid with the next salary.",
        ],
    },
    "6. Health and Safety": {
        "6.1 Personal protective equipment": [
            "In warehouses, high-visibility vests and safety shoes are mandatory at all times. Hard hats are "
            "required in zones marked with a yellow helmet sign, including all loading docks.",
        ],
        "6.2 Forklift operation": [
            "Only employees with a valid Aurora forklift licence may operate forklifts. The licence is renewed "
            "every 3 years after a practical test. The speed limit for forklifts inside buildings is 6 km/h.",
        ],
        "6.3 Driver rest rules": [
            "Drivers must follow EU driving-time rules: a maximum of 9 hours of driving per day, which may be "
            "extended to 10 hours twice a week, and a 45-minute break after 4.5 hours of driving.",
        ],
        "6.4 Reporting incidents": [
            "Every accident, near miss or unsafe situation must be reported in the SafeTrack app within 24 "
            "hours. Serious injuries must also be reported by phone to the Safety Desk on extension 4400.",
        ],
    },
    "7. Information Security": {
        "7.1 Passwords and accounts": [
            "Passwords must be at least 14 characters long. Multi-factor authentication is mandatory for email, "
            "the VPN and all customer systems. Accounts are locked after 5 failed login attempts.",
        ],
        "7.2 Devices": [
            "Company laptops are replaced every 4 years. Personal devices may only access email through the "
            "Aurora Mobile app. Lost or stolen devices must be reported to the IT Service Desk within 2 hours.",
        ],
        "7.3 Data classification": [
            "Information is classified as Public, Internal, Confidential or Restricted. Customer shipment data "
            "is Confidential. Payroll and medical data are Restricted and may only be stored in approved systems.",
        ],
        "7.4 Phishing": [
            "Suspicious emails must be reported with the Report Phishing button in Outlook. Every employee "
            "completes a 30-minute security awareness course each year before 30 June.",
        ],
    },
    "8. Conduct and Ethics": {
        "8.1 Gifts and hospitality": [
            "Employees may accept gifts with a value up to 50 euros. Gifts above this value must be declared in "
            "the Ethics Register within 5 working days and are usually returned or donated.",
        ],
        "8.2 Speaking up": [
            "Concerns about fraud, discrimination or safety can be reported anonymously through the SpeakUp line, "
            "operated by an independent provider and available 24 hours a day in 12 languages.",
        ],
        "8.3 Disciplinary process": [
            "The disciplinary process has three steps: a verbal warning, a written warning and a final written "
            "warning. Written warnings stay on file for 12 months. Gross misconduct may lead to immediate dismissal.",
        ],
    },
}

for chapter, sections in CHAPTERS.items():
    h1(chapter)
    for section, paragraphs in sections.items():
        h2(section)
        for p in paragraphs:
            P(p)
    story.append(PageBreak())

# ---------------- Generated appendices (varied, factual, checkable) ----------------
CITIES = [("Rotterdam", "Netherlands"), ("Amsterdam", "Netherlands"), ("Eindhoven", "Netherlands"),
          ("Antwerp", "Belgium"), ("Brussels", "Belgium"), ("Lyon", "France"), ("Paris", "France"),
          ("Marseille", "France"), ("Lille", "France"), ("Hamburg", "Germany"), ("Duisburg", "Germany"),
          ("Munich", "Germany"), ("Frankfurt", "Germany"), ("Leipzig", "Germany"), ("Warsaw", "Poland"),
          ("Poznan", "Poland"), ("Gdansk", "Poland"), ("Wroclaw", "Poland"), ("Milan", "Italy"),
          ("Verona", "Italy"), ("Bologna", "Italy"), ("Barcelona", "Spain"), ("Madrid", "Spain"),
          ("Valencia", "Spain"), ("Zaragoza", "Spain"), ("Vienna", "Austria"), ("Linz", "Austria"),
          ("Prague", "Czech Republic"), ("Brno", "Czech Republic"), ("Budapest", "Hungary"),
          ("Bratislava", "Slovakia"), ("Copenhagen", "Denmark"), ("Aarhus", "Denmark"),
          ("Gothenburg", "Sweden"), ("Malmo", "Sweden"), ("Zurich", "Switzerland"),
          ("Basel", "Switzerland"), ("Lisbon", "Portugal")]
FIRST = ["Anna", "Pieter", "Lucas", "Marta", "Jonas", "Elena", "Tomasz", "Sofia", "Hugo", "Clara",
         "Mateo", "Ines", "Felix", "Zofia", "Luca", "Noah", "Eva", "Karim", "Lotte", "Mila"]
LAST = ["de Jong", "Moreau", "Schmidt", "Kowalski", "Rossi", "Garcia", "Novak", "Hansen", "Lindberg",
        "Peeters", "Weber", "Bianchi", "Nowak", "Santos", "Horvath", "Berg", "Dubois", "Keller"]
SERVICES = ["cross-dock", "cold chain", "bonded warehouse", "e-commerce fulfilment", "customs clearance",
            "hazardous goods", "port drayage", "rail terminal", "pharma storage", "spare-parts logistics"]

h1("Appendix A. Office and Hub Directory")
P("This appendix lists every Aurora office and hub with its site manager, size, opening year, "
  "specialist services and the emergency contact extension. Site managers are the first point of "
  "contact for visitors, deliveries and local safety questions.")
for i, (city, country) in enumerate(CITIES):
    manager = f"{random.choice(FIRST)} {random.choice(LAST)}"
    size = random.randrange(2_000, 85_000, 500)
    opened = random.randint(2009, 2025)
    staff = random.randint(18, 420)
    services = ", ".join(random.sample(SERVICES, 3))
    docks = random.randint(4, 60)
    ext = 5000 + i * 7
    h2(f"A.{i + 1} {city} ({country})")
    P(f"The {city} site opened in {opened} and is managed by {manager}. It has {size:,} square metres of "
      f"floor space, {docks} loading docks and {staff} employees. Specialist services at {city} are "
      f"{services}. The local emergency extension is {ext}, and the site is open "
      f"{random.choice(['24 hours a day, 7 days a week', 'Monday to Saturday, 06:00 to 22:00', 'Monday to Friday, 07:00 to 19:00'])}.")
    P(f"Visitors to {city} must register at reception at least {random.choice([1, 2, 3])} working day(s) in "
      f"advance and are escorted at all times in operational areas. The nearest public transport stop is "
      f"{random.choice(['a 5-minute walk', 'a 10-minute walk', 'served by a company shuttle every 30 minutes'])}.")
story.append(PageBreak())

h1("Appendix B. Vehicle Fleet Catalogue")
P("The table below lists every vehicle model in the Aurora fleet with its fuel type, payload, number "
  "of units in service and the planned replacement year.")
models = []
for brand in ["Volvo", "Scania", "DAF", "MAN", "Mercedes-Benz", "Iveco", "Renault"]:
    for series in random.sample(["FH", "FM", "R", "S", "XF", "CF", "TGX", "TGS", "Actros", "Arocs",
                                 "S-Way", "T-High", "eActros", "FH Electric"], 5):
        models.append([f"{brand} {series} {random.randint(380, 560)}",
                       random.choice(["Diesel", "HVO biodiesel", "LNG", "Battery electric"]),
                       f"{random.randint(9, 27)} t", str(random.randint(3, 160)), str(random.randint(2026, 2034))])
table([["Model", "Fuel", "Payload", "Units", "Replace by"]] + models, [6 * cm, 3.5 * cm, 2.2 * cm, 1.8 * cm, 2.5 * cm])
story.append(PageBreak())

h1("Appendix C. IT Error Codes and Fixes")
P("Use this list before contacting the IT Service Desk (extension 3100). Each code shows the system, "
  "what it means and the first fix to try.")
SYSTEMS = ["Aurora People", "SafeTrack", "TravelDesk", "Learning Hub", "WMS", "Fleet Portal", "VPN", "Outlook"]
CAUSES = [("session expired", "sign out, close the browser and sign in again"),
          ("MFA code rejected", "check that the phone clock is set automatically, then request a new code"),
          ("missing permission", "ask your manager to request the role in the Access Portal"),
          ("upload too large", "split the file into parts smaller than 25 MB"),
          ("sync conflict", "refresh the page and re-enter the last change"),
          ("certificate error", "connect to the office network once to renew the device certificate"),
          ("licence not assigned", "open a ticket with category 'Licences' and the system name"),
          ("printer offline", "select the printer again in the Follow-Me print queue"),
          ("scanner not paired", "hold the pairing button for 5 seconds and scan the dock QR code"),
          ("quota exceeded", "delete old items or request extra storage in the Self-Service portal")]
for n in range(1, 481):
    system = random.choice(SYSTEMS)
    cause, fix = random.choice(CAUSES)
    code = f"{system.split()[0][:3].upper()}-{1000 + n * 13}"
    h2(f"C.{n} Error {code}")
    P(f"<b>System:</b> {system}. <b>Meaning:</b> {cause}. <b>First fix:</b> {fix}. If the problem "
      f"continues after {random.choice([2, 3, 5])} attempts, raise a ticket with priority "
      f"{random.choice(['P2', 'P3', 'P4'])} and attach a screenshot showing the code {code}.")

story.append(PageBreak())
h1("Appendix D. Glossary")
GLOSSARY = {
    "Cross-docking": "moving goods from inbound to outbound trucks with little or no storage time.",
    "HVO": "hydrotreated vegetable oil, a renewable diesel that cuts CO2 emissions by up to 90 percent.",
    "Incoterms": "standard trade terms that define who pays for transport, insurance and duties.",
    "LTL": "less than truckload, a shipment that does not fill a whole trailer.",
    "FTL": "full truckload, a shipment that uses a whole trailer.",
    "POD": "proof of delivery, the signed or scanned confirmation that goods were received.",
    "WMS": "warehouse management system, the software that tracks stock and picking in our hubs.",
    "SLA": "service level agreement, the delivery and quality targets agreed with a customer.",
    "Bonded warehouse": "a warehouse where imported goods are stored before customs duties are paid.",
    "Drayage": "short-distance transport of containers, usually between a port and a nearby hub.",
}
for term, meaning in GLOSSARY.items():
    P(f"<b>{term}</b>: {meaning}")

doc = Doc(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
          title=f"{COMPANY} Employee Handbook 2026", author=f"{COMPANY} (fictional)")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("written", OUT)
