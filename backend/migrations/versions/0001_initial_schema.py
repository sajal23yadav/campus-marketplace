"""initial schema"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('hostel', sa.String(length=60), nullable=False),
    sa.Column('password_hash', sa.String(length=200), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email')
    )
    op.create_table('listings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('seller_id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=100), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('category', sa.Enum('books', 'electronics', 'cycles', 'room', 'lab', 'sports', 'music', 'other', name='category'), nullable=False),
    sa.Column('condition', sa.Enum('new', 'good', 'worn', name='condition'), nullable=False),
    sa.Column('price', sa.Integer(), nullable=False),
    sa.Column('status', sa.Enum('active', 'reserved', 'sold', 'removed', name='listingstatus'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('search', postgresql.TSVECTOR(), sa.Computed("setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', description), 'B')", persisted=True), nullable=False),
    sa.CheckConstraint('price >= 0 AND price <= 1000000', name='price_range'),
    sa.ForeignKeyConstraint(['seller_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_listings_browse_new', 'listings', [sa.literal_column('id DESC')], unique=False, postgresql_where=sa.text("status = 'active'"))
    op.create_index('ix_listings_browse_price', 'listings', ['price', 'id'], unique=False, postgresql_where=sa.text("status = 'active'"))
    op.create_index('ix_listings_search', 'listings', ['search'], unique=False, postgresql_using='gin')
    op.create_index(op.f('ix_listings_seller_id'), 'listings', ['seller_id'], unique=False)
    op.create_table('images',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('listing_id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=40), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['listing_id'], ['listings.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key')
    )
    op.create_index(op.f('ix_images_listing_id'), 'images', ['listing_id'], unique=False)
    op.create_table('offers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('listing_id', sa.Integer(), nullable=False),
    sa.Column('buyer_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Integer(), nullable=False),
    sa.Column('message', sa.String(length=300), nullable=False),
    sa.Column('status', sa.Enum('pending', 'accepted', 'declined', 'withdrawn', 'completed', name='offerstatus'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('amount > 0 AND amount <= 1000000', name='amount_range'),
    sa.ForeignKeyConstraint(['buyer_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['listing_id'], ['listings.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_offers_buyer_id'), 'offers', ['buyer_id'], unique=False)
    op.create_index(op.f('ix_offers_listing_id'), 'offers', ['listing_id'], unique=False)
    op.create_index('uq_one_deal_per_listing', 'offers', ['listing_id'], unique=True, postgresql_where=sa.text("status IN ('accepted', 'completed')"))
    op.create_index('uq_one_open_offer_per_buyer', 'offers', ['listing_id', 'buyer_id'], unique=True, postgresql_where=sa.text("status = 'pending'"))


def downgrade() -> None:
    op.drop_index('uq_one_open_offer_per_buyer', table_name='offers', postgresql_where=sa.text("status = 'pending'"))
    op.drop_index('uq_one_deal_per_listing', table_name='offers', postgresql_where=sa.text("status IN ('accepted', 'completed')"))
    op.drop_index(op.f('ix_offers_listing_id'), table_name='offers')
    op.drop_index(op.f('ix_offers_buyer_id'), table_name='offers')
    op.drop_table('offers')
    op.drop_index(op.f('ix_images_listing_id'), table_name='images')
    op.drop_table('images')
    op.drop_index(op.f('ix_listings_seller_id'), table_name='listings')
    op.drop_index('ix_listings_search', table_name='listings', postgresql_using='gin')
    op.drop_index('ix_listings_browse_price', table_name='listings', postgresql_where=sa.text("status = 'active'"))
    op.drop_index('ix_listings_browse_new', table_name='listings', postgresql_where=sa.text("status = 'active'"))
    op.drop_table('listings')
    op.drop_table('users')
    for enum in ("offerstatus", "listingstatus", "condition", "category"):
        op.execute(f"DROP TYPE {enum}")
