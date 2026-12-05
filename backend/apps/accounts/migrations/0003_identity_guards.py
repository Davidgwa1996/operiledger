from django.db import migrations

FORWARD = """
CREATE FUNCTION accounts_guard_membership() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE original_owner bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.role = 'owner' THEN
            RAISE EXCEPTION 'The original owner membership is permanent';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'UPDATE' AND
        (OLD.business_id <> NEW.business_id OR OLD.user_id <> NEW.user_id OR
         (OLD.role = 'owner' AND NEW.role <> OLD.role)) THEN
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
CREATE TRIGGER guard_membership BEFORE INSERT OR UPDATE OR DELETE ON accounts_membership
FOR EACH ROW EXECUTE FUNCTION accounts_guard_membership();

CREATE FUNCTION accounts_guard_business_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE has_journal boolean;
BEGIN
    IF NEW.owner_id <> OLD.owner_id THEN
        RAISE EXCEPTION 'Original ownership is permanent';
    END IF;
    IF NEW.currency <> OLD.currency AND to_regclass('ledger_journal') IS NOT NULL THEN
        EXECUTE 'SELECT EXISTS(SELECT 1 FROM ledger_journal WHERE business_id = $1)'
            INTO has_journal USING OLD.id;
        IF has_journal THEN
            RAISE EXCEPTION 'A posted currency change requires a formal migration';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER guard_business_identity BEFORE UPDATE ON business_business
FOR EACH ROW EXECUTE FUNCTION accounts_guard_business_identity();

ALTER TABLE accounts_invitation
  ADD CONSTRAINT invitation_actor_same_business FOREIGN KEY (business_id, issued_by_id)
  REFERENCES accounts_membership (business_id, id);
ALTER TABLE accounts_securityevent
  ADD CONSTRAINT security_actor_same_business FOREIGN KEY (business_id, actor_id)
  REFERENCES accounts_membership (business_id, user_id);
ALTER TABLE accounts_securityevent
  ADD CONSTRAINT security_subject_same_business FOREIGN KEY (business_id, subject_id)
  REFERENCES accounts_membership (business_id, user_id);

CREATE FUNCTION accounts_protect_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Identity audit events are append-only';
END;
$$;
CREATE TRIGGER protect_security_event BEFORE UPDATE OR DELETE ON accounts_securityevent
FOR EACH ROW EXECUTE FUNCTION accounts_protect_event();
"""

REVERSE = """
DROP TRIGGER protect_security_event ON accounts_securityevent;
DROP FUNCTION accounts_protect_event();
ALTER TABLE accounts_securityevent DROP CONSTRAINT security_subject_same_business;
ALTER TABLE accounts_securityevent DROP CONSTRAINT security_actor_same_business;
ALTER TABLE accounts_invitation DROP CONSTRAINT invitation_actor_same_business;
DROP TRIGGER guard_business_identity ON business_business;
DROP FUNCTION accounts_guard_business_identity();
DROP TRIGGER guard_membership ON accounts_membership;
DROP FUNCTION accounts_guard_membership();
"""


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_initial"), ("business", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
