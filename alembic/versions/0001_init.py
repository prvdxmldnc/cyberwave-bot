"""init schema"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0001_init'
down_revision = None
branch_labels = None
depends_on = None


access_level = postgresql.ENUM(
    'subscribers',
    'private',
    'link',
    name='accesslevel',
)
subscription_status = postgresql.ENUM(
    'active',
    'blocked',
    'inactive',
    name='subscriptionstatus',
)
delivery_status = postgresql.ENUM(
    'pending',
    'sent',
    'failed',
    name='deliverystatus',
)

access_level_column = postgresql.ENUM(
    'subscribers',
    'private',
    'link',
    name='accesslevel',
    create_type=False,
)
subscription_status_column = postgresql.ENUM(
    'active',
    'blocked',
    'inactive',
    name='subscriptionstatus',
    create_type=False,
)
delivery_status_column = postgresql.ENUM(
    'pending',
    'sent',
    'failed',
    name='deliverystatus',
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    access_level.create(bind, checkfirst=True)
    subscription_status.create(bind, checkfirst=True)
    delivery_status.create(bind, checkfirst=True)

    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('tg_id', sa.BigInteger(), nullable=False, unique=True),
        sa.Column('username', sa.String(length=255), nullable=True),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('profile_token', sa.String(length=64), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_users_tg_id', 'users', ['tg_id'])
    op.create_index('ix_users_profile_token', 'users', ['profile_token'])

    op.create_table(
        'categories',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('access_level', access_level_column, nullable=False),
        sa.Column('token', sa.String(length=64), nullable=False, unique=True),
        sa.Column('is_deleted', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_categories_token', 'categories', ['token'])

    op.create_table(
        'posts',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('category_id', sa.Integer(), sa.ForeignKey('categories.id'), nullable=True),
        sa.Column('is_offtopic', sa.Boolean(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )

    op.create_table(
        'subscriptions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('subscriber_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('publisher_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('status', subscription_status_column, nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('subscriber_id', 'publisher_id', name='uq_subscriber_publisher'),
    )

    op.create_table(
        'subscription_categories',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('subscription_id', sa.Integer(), sa.ForeignKey('subscriptions.id'), nullable=False),
        sa.Column('category_id', sa.Integer(), sa.ForeignKey('categories.id'), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.UniqueConstraint('subscription_id', 'category_id', name='uq_subscription_category'),
    )

    op.create_table(
        'deliveries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('post_id', sa.Integer(), sa.ForeignKey('posts.id'), nullable=False),
        sa.Column('recipient_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('status', delivery_status_column, nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
    )

    op.create_table(
        'web_nonces',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nonce', sa.String(length=128), nullable=False, unique=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_web_nonces_nonce', 'web_nonces', ['nonce'])


def downgrade() -> None:
    op.drop_index('ix_web_nonces_nonce', table_name='web_nonces')
    op.drop_table('web_nonces')
    op.drop_table('deliveries')
    op.drop_table('subscription_categories')
    op.drop_table('subscriptions')
    op.drop_table('posts')
    op.drop_index('ix_categories_token', table_name='categories')
    op.drop_table('categories')
    op.drop_index('ix_users_profile_token', table_name='users')
    op.drop_index('ix_users_tg_id', table_name='users')
    op.drop_table('users')

    bind = op.get_bind()
    delivery_status.drop(bind, checkfirst=True)
    subscription_status.drop(bind, checkfirst=True)
    access_level.drop(bind, checkfirst=True)
