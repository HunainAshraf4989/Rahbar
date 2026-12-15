BEGIN;
-- Registration notices have no job or transcript. Keep only the reply modality.
ALTER TABLE rahbar.wa_registration_notices
    ADD COLUMN IF NOT EXISTS message_kind text NOT NULL DEFAULT 'text'
    CHECK (message_kind IN ('text', 'audio'));

-- Old jobs sometimes sent both. Derive the type from the accepted Meta replies.
ALTER TABLE rahbar.wa_history
    ADD COLUMN IF NOT EXISTS reply_kind text GENERATED ALWAYS AS (
        CASE WHEN audio_message_id IS NOT NULL AND text_message_id IS NOT NULL THEN 'both'
             WHEN audio_message_id IS NOT NULL THEN 'audio'
             WHEN text_message_id IS NOT NULL THEN 'text' END
    ) STORED;
COMMIT;
