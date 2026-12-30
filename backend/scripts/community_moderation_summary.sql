-- Local operations report. All open reports, plus decisions made in the last 30 days.
-- Target keys exist only inside this statement. No text, media or account data is read.
WITH reports AS (
    SELECT 'discussion' AS channel, d.id, d.reported_comment_id AS target, -1 AS position,
           d.reason, d.created_at, r.created_at AS closed_at, r.outcome, false AS automated
    FROM discussion_reports d
    LEFT JOIN discussion_report_resolutions r ON r.discussion_report_id = d.id
    UNION ALL
    SELECT 'direct_message', d.id, d.direct_message_id, -1, d.reason, d.created_at,
           r.created_at, r.outcome, false
    FROM direct_message_reports d
    LEFT JOIN direct_message_report_resolutions r ON r.direct_message_report_id = d.id
    UNION ALL
    SELECT target_kind, id, COALESCE(subject_id, comment_id, post_id), photo_position,
           reason, created_at, resolved_at, outcome, source = 'automated'
    FROM community_content_reports
), recent AS (
    SELECT *,
           reason IN ('harassment_or_abuse', 'hate_or_discrimination',
                      'privacy_or_personal_information') AS urgent,
           -- Do not merge unrelated reports whose target has disappeared.
           COALESCE(target, id)::text || '/' || position::text AS group_id
    FROM reports
    WHERE closed_at IS NULL OR closed_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
)
SELECT channel,
       count(*) FILTER (WHERE closed_at IS NULL) AS pending_reports,
       count(*) FILTER (WHERE closed_at IS NULL AND automated) AS automated_pending,
       count(DISTINCT group_id) FILTER (WHERE closed_at IS NULL) AS pending_targets,
       count(DISTINCT group_id) FILTER (WHERE closed_at IS NULL AND urgent) AS urgent_targets,
       min(created_at) FILTER (WHERE closed_at IS NULL AND urgent) AS oldest_urgent_at,
       count(*) FILTER (WHERE closed_at IS NOT NULL) AS decisions_30d,
       count(*) FILTER (WHERE closed_at IS NOT NULL AND outcome <> 'no_action') AS removals_30d,
       count(*) FILTER (WHERE closed_at IS NOT NULL AND urgent) AS urgent_decisions_30d,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM closed_at - created_at))
           FILTER (WHERE closed_at IS NOT NULL AND urgent) AS urgent_median_seconds,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY extract(epoch FROM closed_at - created_at))
           FILTER (WHERE closed_at IS NOT NULL AND urgent) AS urgent_p95_seconds
FROM recent
GROUP BY channel
ORDER BY channel;
