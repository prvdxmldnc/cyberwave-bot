"""remove web_nonces and add access requests"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0003_remove_web_add_access_requests'
down_revision = '0002_reactions_replies'
branch_labels = None
depends_on = None


access_request_status = postgresql.ENUM(
    'pending',
    'approved',
    'rejected',
    name='accessrequeststatus',
)
access_request_status_col = postgresql.ENUM(
    'pending',
    'approved',
    'rejected',
    name='accessrequeststatus',
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    access_request_status.create(bind, checkfirst=True)

    op.create_table(
        'access_requests',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('requester_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('status', access_request_status_col, nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )

    op.drop_index('ix_web_nonces_nonce', table_name='web_nonces')
    op.drop_table('web_nonces')


def downgrade() -> None:
    op.create_table(
        'web_nonces',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nonce', sa.String(length=128), nullable=False, unique=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_web_nonces_nonce', 'web_nonces', ['nonce'])

    op.drop_table('access_requests')
    access_request_status.drop(op.get_bind(), checkfirst=True)
