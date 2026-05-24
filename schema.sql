-- Live Agenda Tracker Database Schema
-- Compatible with local PostgreSQL and Supabase instances

-- 1. Create target schema
CREATE SCHEMA IF NOT EXISTS agendatrack;

-- 2. Create Agenda Items Table
CREATE TABLE IF NOT EXISTS agendatrack.agenda_items (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    start_time TIMESTAMP WITH TIME ZONE NOT NULL,
    end_time TIMESTAMP WITH TIME ZONE NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Create System State Table (Enforces exactly one row of settings)
CREATE TABLE IF NOT EXISTS agendatrack.state (
    id INT PRIMARY KEY DEFAULT 1,
    mode VARCHAR(10) DEFAULT 'auto' CHECK (mode IN ('auto', 'manual')),
    manual_active_item_id INT REFERENCES agendatrack.agenda_items(id) ON DELETE SET NULL,
    CONSTRAINT one_row CHECK (id = 1)
);

-- 4. Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_agenda_items_start_time ON agendatrack.agenda_items(start_time);
CREATE INDEX IF NOT EXISTS idx_agenda_items_time_range ON agendatrack.agenda_items(start_time, end_time);

-- 5. Insert default state row if not already present
INSERT INTO agendatrack.state (id, mode)
VALUES (1, 'auto')
ON CONFLICT (id) DO NOTHING;

-- 6. High-Fidelity Seeding (Dynamic dates relative to CURRENT_TIMESTAMP)
-- Ensures the live tracker has active, past, and upcoming events immediately upon creation!
DO $$
DECLARE
    item_count INT;
BEGIN
    SELECT COUNT(*) INTO item_count FROM agendatrack.agenda_items;
    
    IF item_count = 0 THEN
        -- Clear state manual active pointer just in case
        UPDATE agendatrack.state SET manual_active_item_id = NULL WHERE id = 1;
        
        -- Insert dynamic sample records
        INSERT INTO agendatrack.agenda_items (name, start_time, end_time, description) VALUES
        (
            'Conference Keynote: The Future of Serverless Python',
            CURRENT_TIMESTAMP - INTERVAL '1 hour 30 minutes',
            CURRENT_TIMESTAMP - INTERVAL '45 minutes',
            'Opening remarks, announcements, and high-level vision of Python serverless architectures on modern cloud platforms.'
        ),
        (
            'Interactive Workshop: Tailwind Glassmorphic Interfaces',
            CURRENT_TIMESTAMP - INTERVAL '40 minutes',
            CURRENT_TIMESTAMP - INTERVAL '5 minutes',
            'Deep dive into styling with transparency, backdrop filters, CSS custom properties, and micro-interactions.'
        ),
        (
            'Live Panel: Supabase as the Modern Backend for Flask',
            CURRENT_TIMESTAMP - INTERVAL '2 minutes',
            CURRENT_TIMESTAMP + INTERVAL '35 minutes',
            'Discussion between core engineers regarding real-time synchronization, edge functions, and OAuth integrations in Flask.'
        ),
        (
            'Fireside Chat: Designing Premium UI/UX for Live Apps',
            CURRENT_TIMESTAMP + INTERVAL '40 minutes',
            CURRENT_TIMESTAMP + INTERVAL '1 hour 20 minutes',
            'Exploring HSL-customizable color spaces, interactive canvas designs, and maintaining high Core Web Vitals performance.'
        ),
        (
            'Q&A Session & Closing Remarks',
            CURRENT_TIMESTAMP + INTERVAL '1 hour 30 minutes',
            CURRENT_TIMESTAMP + INTERVAL '2 hours 10 minutes',
            'Open-floor audience questions, community updates, and final remarks from the organizing committee.'
        );
        
        RAISE NOTICE 'Dynamic sample agenda seeded successfully.';
    ELSE
        RAISE NOTICE 'Agenda items already exist, skipping seeding.';
    END IF;
END $$;
