"""initial

Revision ID: 0001_initial
Revises: 
Create Date: 2026-03-11 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('registration', sa.String(), nullable=True),
        sa.Column('icao_id', sa.String(), nullable=True),
        sa.Column('atsu_address', sa.String(), nullable=True),
        sa.Column('channel_freq', sa.Integer(), nullable=True),
        sa.Column('raw', sa.Text(), nullable=True),
        sa.Column('crc', sa.String(), nullable=True),
    )
    op.create_table('tags',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id')),
        sa.Column('tag_number', sa.Integer(), nullable=True),
        sa.Column('tag_name', sa.String(), nullable=True),
        sa.Column('raw_value', sa.String(), nullable=True),
        sa.Column('details_json', sa.Text(), nullable=True),
    )
    op.create_table('basic_reports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id')),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('altitude', sa.Float(), nullable=True),
        sa.Column('timestamp', sa.String(), nullable=True),
        sa.Column('position_accuracy', sa.String(), nullable=True),
        sa.Column('nav_redundancy', sa.String(), nullable=True),
        sa.Column('tcas', sa.String(), nullable=True),
        sa.Column('raw_details', sa.Text(), nullable=True),
    )
    op.create_table('predicted_route',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id')),
        sa.Column('next_lat', sa.Float(), nullable=True),
        sa.Column('next_lon', sa.Float(), nullable=True),
        sa.Column('next_alt', sa.Float(), nullable=True),
        sa.Column('next_eta', sa.String(), nullable=True),
        sa.Column('nextp1_lat', sa.Float(), nullable=True),
        sa.Column('nextp1_lon', sa.Float(), nullable=True),
        sa.Column('nextp1_alt', sa.Float(), nullable=True),
        sa.Column('raw_details', sa.Text(), nullable=True),
    )
    op.create_table('meteorological',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id')),
        sa.Column('wind_speed', sa.Float(), nullable=True),
        sa.Column('true_wind_direction', sa.Float(), nullable=True),
        sa.Column('temperature', sa.Float(), nullable=True),
        sa.Column('raw_details', sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_table('meteorological')
    op.drop_table('predicted_route')
    op.drop_table('basic_reports')
    op.drop_table('tags')
    op.drop_table('messages')
