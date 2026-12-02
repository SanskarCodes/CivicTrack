from abc import ABC, abstractmethod
from datetime import date

class CivicTrackException(Exception):
    """Base exception for CivicTrack business rules."""

class InvalidComplaintStatus(CivicTrackException):
    pass

class User(ABC):
    def __init__(self, user_id, name, email, role, department=None):
        self.user_id = user_id
        self.name = name
        self.email = email
        self.role = role
        self.department = department

    @abstractmethod
    def dashboard_name(self):
        pass

class Citizen(User):
    def dashboard_name(self):
        return "My Civic Dashboard"

class Officer(User):
    def dashboard_name(self):
        return "Officer Workspace"

class Admin(User):
    def dashboard_name(self):
        return "Municipal Command Centre"

class ProgressUpdate:
    def __init__(self, message, status, created_at, author):
        self.message = message
        self.status = status
        self.created_at = created_at
        self.author = author

class Complaint:
    VALID_STATUSES = {"Pending", "Assigned", "In Progress", "Resolved", "Reopened"}
    PRIORITY_ORDER = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}

    def __init__(self, complaint_id, title, category, description, location,
                 ward, priority, status, department, due_date, created_at,
                 citizen_id, officer_id=None):
        self.complaint_id = complaint_id
        self.title = title
        self.category = category
        self.description = description
        self.location = location
        self.ward = ward
        self.priority = priority
        self.__status = status
        self.department = department
        self.due_date = due_date
        self.created_at = created_at
        self.citizen_id = citizen_id
        self.officer_id = officer_id
        self.updates = []  # Composition: each complaint owns its progress history.

    @property
    def status(self):
        return self.__status

    def change_status(self, status):
        if status not in self.VALID_STATUSES:
            raise InvalidComplaintStatus(f"Unsupported status: {status}")
        self.__status = status

    @staticmethod
    def days_overdue(due_date, status):
        if status == "Resolved":
            return 0
        return max((date.today() - date.fromisoformat(str(due_date)[:10])).days, 0)

    @classmethod
    def from_record(cls, record):
        return cls(
            record["id"], record["title"], record["category"], record["description"],
            record["location"], record["ward"], record["priority"], record["status"],
            record["department"], record["due_date"], record["created_at"],
            record["citizen_id"], record["officer_id"]
        )

    def __lt__(self, other):
        return self.PRIORITY_ORDER.get(self.priority, 0) < self.PRIORITY_ORDER.get(other.priority, 0)

class DepartmentHandler(ABC):
    @abstractmethod
    def assignment_message(self, complaint):
        pass

class RoadsDepartment(DepartmentHandler):
    def assignment_message(self, complaint):
        return f"Road maintenance team has been notified about {complaint}."

class SanitationDepartment(DepartmentHandler):
    def assignment_message(self, complaint):
        return f"Sanitation team has been notified about {complaint}."

class GeneralDepartment(DepartmentHandler):
    def assignment_message(self, complaint):
        return f"The responsible municipal team has been notified about {complaint}."
