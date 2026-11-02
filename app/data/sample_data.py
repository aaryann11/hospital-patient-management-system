from datetime import date, time, datetime
import bcrypt

USERS = [
    {"user_id": 1, "email": "admin@hms.local", "role": "admin",
     "display_name": "Admin", "doctor_id": None, "patient_id": None, "is_active": True},
    {"user_id": 2, "email": "john.smith@gmail.com", "role": "doctor",
     "display_name": "Dr. John Smith", "doctor_id": 1, "patient_id": None, "is_active": True},
    {"user_id": 3, "email": "karen.doe@gmail.com", "role": "doctor",
     "display_name": "Dr. Karen Doe", "doctor_id": 2, "patient_id": None, "is_active": True},
    {"user_id": 4, "email": "nurse.brown@hms.local", "role": "nurse",
     "display_name": "Nurse Sarah Brown", "doctor_id": None, "patient_id": None, "is_active": True},
    {"user_id": 5, "email": "mark.hamil@example.com", "role": "patient",
     "display_name": "Mark Hamil", "doctor_id": None, "patient_id": 1, "is_active": True},
    {"user_id": 6, "email": "anne.hathaway@example.com", "role": "patient",
     "display_name": "Anne Hathaway", "doctor_id": None, "patient_id": 2, "is_active": True},
]

DEMO_PASSWORD = "demo1234"
_DEMO_HASH = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt()).decode()
for _user in USERS:
  _user["password_hash"] = _DEMO_HASH

DEPARTMENTS = [
    {"department_id":1, "department_name":"Cardiology", "extension":"101", "is_archived": False},
    {"department_id":2, "department_name":"Neurology", "extension":"102", "is_archived": False}
]

APPOINTMENTS = [
    {"appointment_id":1, "patient_id":1, "doctor_id":1, "department_id":1, "date": date(2026, 10, 27), "time": time(10,30)},
    # past visit with Dr. Karen Doe, no consultation recorded
    {"appointment_id":2, "patient_id":1, "doctor_id":2, "department_id":2, "date": date(2026, 10, 20), "time": time(14,0)},
    # upcoming visits (no consultation yet)
    {"appointment_id":3, "patient_id":2, "doctor_id":1, "department_id":1, "date": date(2026, 11, 3), "time": time(9,0)},
    {"appointment_id":4, "patient_id":1, "doctor_id":1, "department_id":1, "date": date(2026, 11, 10), "time": time(11,30)}
]

DOCTORS = [
    {
        "doctor_id":1, 
        "department_id":1,
        "first_name":"John",
        "last_name":"Smith",
        "specialization":"Pediatric Cardiology",
        "email":"john.smith@gmail.com",
        "is_archived": False,
        "archived_at": None
    },
    {
        "doctor_id":2, 
        "department_id":2,
        "first_name":"Karen",
        "last_name":"Doe",
        "specialization":"Epilepsy",
        "email":"karen.doe@gmail.com",
        "is_archived": False,
        "archived_at": None
    }
]

PATIENTS = [
    {
        "patient_id": 1,
        "first_name": "Mark",
        "last_name": "Hamil",
        "gender": "M",
        "dob": date(1951, 9, 25),
        "blood_group": "A+",
        "contact":"8963126784",
        "is_archived": False,
        "archived_at": None

    },
    {
        "patient_id": 2,
        "first_name": "Anne",
        "last_name": "Hathaway",
        "gender": "F",
        "dob": date(1982, 11, 12),
        "blood_group": "B-",
        "contact":"9156784366",
        "is_archived": False,
        "archived_at": None
    
    }
]

CONSULTATIONS = [
    {
        "consultation_id":1, 
        "appointment_id": 1, 
        "symptoms": "Mild fever, whooping cough, pain in the back.", 
        "diagnosis" : "Common Flu", 
        "doctor_notes":"Prescribed Antibiotics, antihistamines, Tylenol and Flu shot since patient is not upto date with thier vaccines."
    }
]

PRESCRIPTIONS = [
    {
        "prescription_id": 1, 
        "consultation_id": 1,
        "issued_at": datetime(2026, 10, 27, 9, 30)
    }
]

PRESCRIPTION_ITEMS = [
    {
        
        "item_id":1, 
        "prescription_id":1, 
        "medicine_name":"Tylenol", 
        "dosage":"100 mg", 
        "frequency":"Daily", 
        "duration":"7 days", 
        "instructions":"Mornings, after food and Evenings, after food"
    }
]