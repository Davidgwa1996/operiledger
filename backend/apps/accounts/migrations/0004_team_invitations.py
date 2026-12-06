from django.db import migrations, models
from django.db.models import Q

# Keep the founder constraint and the original Business.owner identity. Co-owners
# are a distinct operational role; they cannot become or remove the founder.
FORWARD = """
CREATE OR REPLACE FUNCTION accounts_guard_membership() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE original_owner bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.role IN ('owner', 'co_owner') THEN
            RAISE EXCEPTION 'Owner membership history is permanent';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'UPDATE' AND
        (OLD.business_id <> NEW.business_id OR OLD.user_id <> NEW.user_id OR
         (OLD.role IN ('owner','co_owner') AND NEW.role <> OLD.role) OR
         (NEW.role IN ('owner','co_owner') AND NEW.role <> OLD.role)) THEN
        RAISE EXCEPTION 'Membership identity is permanent';
    END IF;
    SELECT owner_id INTO STRICT original_owner FROM business_business WHERE id = NEW.business_id;
    IF (NEW.role = 'owner') <> (original_owner = NEW.user_id) OR
        (NEW.role = 'owner' AND NEW.status <> 'approved') THEN
        RAISE EXCEPTION 'Invalid original owner membership';
    END IF;
    IF jsonb_typeof(NEW.permissions) <> 'array' OR
        (NEW.role <> 'manager' AND NEW.permissions <> '[]'::jsonb) THEN
        RAISE EXCEPTION 'Invalid membership grants';
    END IF;
    IF TG_OP = 'UPDATE' AND (OLD.status, OLD.role, OLD.permissions)
        IS DISTINCT FROM (NEW.status, NEW.role, NEW.permissions) THEN
        NEW.session_version := GREATEST(OLD.session_version + 1, NEW.session_version);
    END IF;
    RETURN NEW;
END;
$$;
"""
ROLES = [("owner", "Owner"), ("co_owner", "Co-owner"), ("manager", "Manager"), ("employee", "Employee")]


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_identity_guards")]
    operations = [
        migrations.AddField(model_name="invitation", name="verified_flow", field=models.BooleanField(default=False)),
        migrations.AddField(model_name="invitation", name="grants", field=models.JSONField(default=list)),
        migrations.AddField(model_name="invitation", name="revoked_at", field=models.DateTimeField(null=True)),
        migrations.AlterField(model_name="invitation", name="role", field=models.CharField(choices=ROLES, max_length=10)),
        migrations.AlterField(model_name="membership", name="role", field=models.CharField(choices=ROLES, default="employee", max_length=10)),
        migrations.RemoveConstraint(model_name="membership", name="member_role_valid"),
        migrations.AddConstraint(model_name="membership", constraint=models.CheckConstraint(condition=Q(role__in=["owner", "co_owner", "manager", "employee"]), name="member_role_valid")),
        migrations.RunSQL(FORWARD),
    ]
