<?php
declare(strict_types=1);
require_once __DIR__.'/bvp-odds-adapter.php';

// Accept a response supplied by an authorized transport. No network calls here.
function collectBoatcastOdds(callable $fetch, string $date, int $venue, int $race): array {
    $fixed = null;
    $result = collectBvpOdds(static function ($d, $v, $r) use ($fetch, &$fixed) {
        $response = $fetch($d, $v, $r);
        $raw = is_array($response) ? $response : $response->getValue();
        if (!is_array($raw) || !is_bool($raw['is_fixed'] ?? null)) {
            throw new RuntimeException('Invalid BOATCAST response');
        }
        $fixed = $raw['is_fixed'];
        return $raw;
    }, $date, $venue, $race);
    $result['source'] = 'boatcast';
    $result['is_fixed'] = $fixed;
    return $result;
}
