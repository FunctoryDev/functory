"""user_profiles + user_follows hardening (PostgreSQL, idempotent)"""

from alembic import op
import sqlalchemy as sa

# --- Révisions ---
revision = "ccd67cf28965"
down_revision = "0771cc8694f3"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect != "postgresql":
        # Fallback générique minimal (SQLite/dev). On ne tente pas d’être exhaustif.
        # Crée la table si absente, sans backfill sophistiqué.
        op.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
          user_id         VARCHAR(36) PRIMARY KEY,
          display_name    VARCHAR(80),
          bio             VARCHAR(600),
          website_url     VARCHAR(200),
          location        VARCHAR(120),
          avatar_file_id  VARCHAR(36),
          banner_file_id  VARCHAR(36),
          links_json      TEXT NOT NULL DEFAULT '{}',
          prefs_json      TEXT NOT NULL DEFAULT '{}',
          followers_count INTEGER NOT NULL DEFAULT 0,
          following_count INTEGER NOT NULL DEFAULT 0,
          created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
          updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
          CONSTRAINT fk_up_user    FOREIGN KEY (user_id)        REFERENCES users(id)       ON DELETE CASCADE,
          CONSTRAINT fk_up_avatar  FOREIGN KEY (avatar_file_id) REFERENCES file_assets(id) ON DELETE SET NULL,
          CONSTRAINT fk_up_banner  FOREIGN KEY (banner_file_id) REFERENCES file_assets(id) ON DELETE SET NULL
        );
        """)
        op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_display_name   ON user_profiles(display_name);")
        op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_updated_at     ON user_profiles(updated_at);")
        op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_avatar_file_id ON user_profiles(avatar_file_id);")
        op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_banner_file_id ON user_profiles(banner_file_id);")
        op.execute("""
        INSERT INTO user_profiles (user_id, followers_count, following_count, links_json, prefs_json, created_at, updated_at)
        SELECT u.id, 0, 0, '{}', '{}', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM users u
        WHERE NOT EXISTS (SELECT 1 FROM user_profiles p WHERE p.user_id = u.id);
        """)
        # user_follows
        op.execute("ALTER TABLE user_follows ADD COLUMN IF NOT EXISTS created_at TEXT;")
        op.execute("UPDATE user_follows SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL;")
        op.execute("CREATE INDEX IF NOT EXISTS ix_follow_followed_created ON user_follows (followed_user_id, created_at);")
        op.execute("CREATE INDEX IF NOT EXISTS ix_follow_follower_created ON user_follows (follower_user_id, created_at);")
        # triggers anti-self (sqlite style)
        op.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_user_follows_no_self_insert
        BEFORE INSERT ON user_follows
        FOR EACH ROW
        WHEN NEW.follower_user_id = NEW.followed_user_id
        BEGIN
          SELECT RAISE(ABORT, 'ck_follow_no_self violated');
        END;""")
        op.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_user_follows_no_self_update
        BEFORE UPDATE ON user_follows
        FOR EACH ROW
        WHEN NEW.follower_user_id = NEW.followed_user_id
        BEGIN
          SELECT RAISE(ABORT, 'ck_follow_no_self violated');
        END;""")
        return

    # ==================== POSTGRES ====================

    # 1) user_profiles: création sûre + colonnes/contraintes/index + backfill ON CONFLICT
    op.execute("""
    CREATE TABLE IF NOT EXISTS user_profiles (
      user_id         VARCHAR(36) PRIMARY KEY,
      display_name    VARCHAR(80),
      bio             VARCHAR(600),
      website_url     VARCHAR(200),
      location        VARCHAR(120),
      avatar_file_id  VARCHAR(36),
      banner_file_id  VARCHAR(36),
      links_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
      prefs_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
      followers_count INTEGER NOT NULL DEFAULT 0,
      following_count INTEGER NOT NULL DEFAULT 0,
      created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # FK (créées si absentes)
    op.execute("""
    DO $$
    BEGIN
      IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_up_user'
      ) THEN
        ALTER TABLE user_profiles
          ADD CONSTRAINT fk_up_user
          FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
      END IF;

      IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_up_avatar'
      ) THEN
        ALTER TABLE user_profiles
          ADD CONSTRAINT fk_up_avatar
          FOREIGN KEY (avatar_file_id) REFERENCES file_assets(id) ON DELETE SET NULL;
      END IF;

      IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_up_banner'
      ) THEN
        ALTER TABLE user_profiles
          ADD CONSTRAINT fk_up_banner
          FOREIGN KEY (banner_file_id) REFERENCES file_assets(id) ON DELETE SET NULL;
      END IF;
    END $$;
    """)

    # Index
    op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_display_name   ON user_profiles(display_name);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_updated_at     ON user_profiles(updated_at);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_avatar_file_id ON user_profiles(avatar_file_id);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_user_profiles_banner_file_id ON user_profiles(banner_file_id);")

    # Backfill idempotent (avec ON CONFLICT)
    op.execute("""
    INSERT INTO user_profiles (
      user_id, followers_count, following_count, links_json, prefs_json, created_at, updated_at
    )
    SELECT
      u.id,
      COALESCE((SELECT COUNT(*) FROM user_follows f WHERE f.followed_user_id = u.id), 0),
      COALESCE((SELECT COUNT(*) FROM user_follows f WHERE f.follower_user_id = u.id), 0),
      '{}'::jsonb, '{}'::jsonb, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
    FROM users u
    ON CONFLICT (user_id) DO NOTHING;
    """)

    # 2) user_follows: created_at + check + indexes
    op.execute("ALTER TABLE user_follows ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;")

    # Contrainte anti self-follow si absente
    op.execute("""
    DO $$
    BEGIN
      IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'ck_follow_no_self'
      ) THEN
        ALTER TABLE user_follows
          ADD CONSTRAINT ck_follow_no_self CHECK (follower_user_id <> followed_user_id);
      END IF;
    END $$;
    """)

    # Index de liste/pagination
    op.execute("CREATE INDEX IF NOT EXISTS ix_follow_followed_created ON user_follows (followed_user_id, created_at);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_follow_follower_created ON user_follows (follower_user_id, created_at);")


def downgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect != "postgresql":
        # Fallback générique
        op.execute("DROP INDEX IF EXISTS ix_follow_follower_created;")
        op.execute("DROP INDEX IF EXISTS ix_follow_followed_created;")
        op.execute("DROP TRIGGER IF EXISTS trg_user_follows_no_self_insert;")
        op.execute("DROP TRIGGER IF EXISTS trg_user_follows_no_self_update;")
        # on laisse la colonne created_at
        op.execute("DROP INDEX IF EXISTS ix_user_profiles_banner_file_id;")
        op.execute("DROP INDEX IF EXISTS ix_user_profiles_avatar_file_id;")
        op.execute("DROP INDEX IF EXISTS ix_user_profiles_updated_at;")
        op.execute("DROP INDEX IF EXISTS ix_user_profiles_display_name;")
        op.execute("DROP TABLE IF EXISTS user_profiles;")
        return

    # Postgres
    op.execute("DROP INDEX IF EXISTS ix_follow_follower_created;")
    op.execute("DROP INDEX IF EXISTS ix_follow_followed_created;")
    op.execute("""
    DO $$
    BEGIN
      IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_follow_no_self') THEN
        ALTER TABLE user_follows DROP CONSTRAINT ck_follow_no_self;
      END IF;
    END $$;
    """)
    # (on conserve created_at; safe)

    op.execute("DROP INDEX IF EXISTS ix_user_profiles_banner_file_id;")
    op.execute("DROP INDEX IF EXISTS ix_user_profiles_avatar_file_id;")
    op.execute("DROP INDEX IF EXISTS ix_user_profiles_updated_at;")
    op.execute("DROP INDEX IF EXISTS ix_user_profiles_display_name;")

    # Drop FKs si présentes, puis table
    op.execute("""
    DO $$
    BEGIN
      IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_up_banner') THEN
        ALTER TABLE user_profiles DROP CONSTRAINT fk_up_banner;
      END IF;
      IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_up_avatar') THEN
        ALTER TABLE user_profiles DROP CONSTRAINT fk_up_avatar;
      END IF;
      IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_up_user') THEN
        ALTER TABLE user_profiles DROP CONSTRAINT fk_up_user;
      END IF;
    END $$;
    """)
    op.execute("DROP TABLE IF EXISTS user_profiles;")
