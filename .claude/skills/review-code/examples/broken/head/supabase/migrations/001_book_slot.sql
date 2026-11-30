-- ST-01 (broken fixture)
create table bookings (id bigint primary key, room text, starts_at timestamptz, ends_at timestamptz);
grant insert, update on bookings to authenticated;
create function cancel_slot(p_id bigint) returns void language sql as $$ delete from bookings where id = p_id $$;
