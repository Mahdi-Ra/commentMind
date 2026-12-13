<?php
defined('ABSPATH') || exit;

class CMMIND_Moderator {

    private const REPLY_AGENT = 'CommentMind AI';

    private CMMIND_Settings $settings;
    private CMMIND_API      $api;
    private array $pending_replies = [];
    private array $pending_spam = [];
    private array $intercepted_fingerprints = [];

    public function __construct(CMMIND_Settings $settings) {
        $this->settings = $settings;
        $this->api = new CMMIND_API(
            $settings->get('api_key'),
            $settings->get('api_url')
        );

        // Hook to post the AI reply after comment is saved
        add_action('comment_post', [$this, 'post_ai_reply'], 20, 2);
        // Some custom review forms insert comments directly and skip
        // preprocess_comment/comment_post. This catches those persisted reviews.
        add_action('wp_insert_comment', [$this, 'handle_inserted_comment'], 20, 2);
    }

    /**
     * Called via preprocess_comment filter — runs BEFORE comment is saved.
     * The reply is kept in memory for the current comment-submission request.
     * This avoids cross-request transient collisions for identical comments.
     */
    public function handle_new_comment(array $commentdata): array {
        // Skip trackbacks/pingbacks
        if (in_array($commentdata['comment_type'] ?? '', ['trackback', 'pingback'], true)) {
            return $commentdata;
        }

        $fingerprint = $this->comment_fingerprint($commentdata);
        $this->intercepted_fingerprints[$fingerprint] = true;
        $result = $this->api->analyze_comment($commentdata);

        if (is_wp_error($result)) {
            // Log and let WP handle it normally on API failure
            error_log('[CommentMind] API error: ' . $result->get_error_message());
            return $commentdata;
        }

        $status     = $result['status']    ?? 'approved';
        $ai_reply   = $result['ai_reply']  ?? null;
        // WordPress calculates its own status after this filter runs. Keep the
        // decision until comment_post, then use WordPress' spam API directly.
        if ($status === 'spam' && $this->settings->get('auto_spam')) {
            $this->pending_spam[$fingerprint] = true;
            return $commentdata;
        }

        // Auto-approve
        if (in_array($status, ['approved', 'replied'], true) && $this->settings->get('auto_approve')) {
            $commentdata['comment_approved'] = 1;
        }

        // Save the reply for comment_post, which runs in this same request after insert.
        if ($ai_reply && $this->settings->get('auto_reply')) {
            $this->pending_replies[$fingerprint] = [
                'reply' => $ai_reply,
                'commentmind_comment_id' => (string) ($result['comment_id'] ?? ''),
            ];
        }

        return $commentdata;
    }

    /**
     * Fallback for custom themes/plugins that call wp_insert_comment directly
     * instead of WordPress's normal preprocess_comment pipeline.
     */
    public function handle_inserted_comment(int $comment_id, $comment): void {
        if (! $comment instanceof WP_Comment) {
            $comment = get_comment($comment_id);
        }
        if (! $comment || $comment->comment_agent === self::REPLY_AGENT) {
            return;
        }
        if (in_array($comment->comment_type, ['trackback', 'pingback'], true)) {
            return;
        }

        $fingerprint = $this->comment_fingerprint((array) $comment);
        if (isset($this->intercepted_fingerprints[$fingerprint])) {
            return;
        }

        $result = $this->api->analyze_comment((array) $comment);
        if (is_wp_error($result)) {
            error_log('[CommentMind] API fallback error: ' . $result->get_error_message());
            return;
        }

        $status = $result['status'] ?? 'approved';
        if ($status === 'spam' && $this->settings->get('auto_spam')) {
            wp_spam_comment($comment_id);
            return;
        }
        if (in_array($status, ['approved', 'replied'], true) && $this->settings->get('auto_approve')) {
            wp_set_comment_status($comment_id, 'approve');
        }
        if (! empty($result['ai_reply']) && $this->settings->get('auto_reply')) {
            $this->publish_reply(
                $comment,
                (string) $result['ai_reply'],
                (string) ($result['comment_id'] ?? '')
            );
        }
    }

    /**
     * Called via comment_post action — comment is now saved with its ID.
     * Post the AI reply as a child comment.
     */
    public function post_ai_reply(int $comment_id, $comment_approved): void {
        $comment = get_comment($comment_id);
        if (! $comment) {
            return;
        }

        $fingerprint = $this->comment_fingerprint((array) $comment);
        $is_spam = $this->pending_spam[$fingerprint] ?? false;
        unset($this->pending_spam[$fingerprint]);

        if ($is_spam) {
            wp_spam_comment($comment_id);
            return;
        }

        if (! $this->settings->get('auto_reply')) {
            return;
        }

        $pending_reply = $this->pending_replies[$fingerprint] ?? null;
        unset($this->pending_replies[$fingerprint]);

        if (! is_array($pending_reply) || empty($pending_reply['reply'])) {
            return;
        }
        $this->publish_reply(
            $comment,
            (string) $pending_reply['reply'],
            (string) ($pending_reply['commentmind_comment_id'] ?? '')
        );
    }

    private function publish_reply(WP_Comment $comment, string $ai_reply, string $commentmind_comment_id): void {

        // Determine who posts the reply
        $reply_user_id = (int) $this->settings->get('reply_as_user');
        $reply_author  = 'Support';
        $reply_email   = get_bloginfo('admin_email');

        if ($reply_user_id) {
            $user = get_user_by('id', $reply_user_id);
            if ($user) {
                $reply_author = $user->display_name;
                $reply_email  = $user->user_email;
            }
        }

        $reply_comment_id = wp_insert_comment([
            'comment_post_ID'      => $comment->comment_post_ID,
            'comment_parent'       => $comment->comment_ID,
            'comment_author'       => $reply_author,
            'comment_author_email' => $reply_email,
            'comment_content'      => $ai_reply,
            'comment_approved'     => 1,
            'comment_agent'        => self::REPLY_AGENT,
            'user_id'              => $reply_user_id,
        ]);
        $this->api->report_publication(
            $commentmind_comment_id,
            $reply_comment_id ? 'published' : 'failed',
            $reply_comment_id ? (int) $reply_comment_id : null
        );
    }

    private function comment_fingerprint(array $commentdata): string {
        return hash('sha256', implode('|', [
            (string) ($commentdata['comment_post_ID'] ?? ''),
            (string) ($commentdata['comment_content'] ?? ''),
            (string) ($commentdata['comment_author_email'] ?? ''),
        ]));
    }
}
