import pytest
from app import create_app
from config import TestConfig
from models import (
    db,
    ClassGroup,
    Room,
    RoomAvailability,
    Subject,
    Teacher,
    TeacherAvailability,
    TeacherSubjectQualification,
)
from services.seed_service import seed_official_sample_data


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.drop_all()
        db.create_all()
        seed_official_sample_data(force=True)
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def qualify_deshmukh_dsa(app):
    """Explicitly configure Deshmukh as qualified for DSA (synthetic test fixture)."""
    with app.app_context():
        deshmukh = Teacher.query.filter_by(name="Deshmukh").first()
        dsa = Subject.query.filter_by(name="DSA").first()
        db.session.add(
            TeacherSubjectQualification(
                teacher_id=deshmukh.id,
                subject_id=dsa.id,
                is_qualified=True,
                notes="Synthetic test fixture qualification",
            )
        )
        db.session.commit()
