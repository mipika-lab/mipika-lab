<?php
declare(strict_types=1);
require_once __DIR__.'/bvp-odds-normalizer.php';

// Transport is supplied by the caller; this adapter does not initiate
// external requests by itself or configure browser impersonation.
function collectBvpOdds(callable $fetch, string $date, int $venue, int $race): array {
    $parsed = DateTimeImmutable::createFromFormat('!Y-m-d', $date);
    if (!$parsed || $parsed->format('Y-m-d') !== $date || $venue < 1 || $venue > 24 || $race < 1 || $race > 12) {
        throw new InvalidArgumentException('Invalid race identity');
    }
    $started = hrtime(true);
    $raw = $fetch($date, $venue, $race);
    if (!is_array($raw) || ($raw['date'] ?? null) !== $date ||
        ($raw['stadium_number'] ?? null) !== $venue || ($raw['race_number'] ?? null) !== $race) {
        throw new RuntimeException('Race identity mismatch');
    }
    $markets = normalizeBvpOdds($raw);
    $available = [];
    foreach ($markets as $market => $entries) {
        $available[$market] = count(array_filter($entries, static fn($v) =>
            is_array($v) ? $v['lower_limit'] !== null : $v !== null));
    }
    return [
        'date' => $date, 'stadium_number' => $venue, 'race_number' => $race,
        'fetched_at' => gmdate('c'),
        'elapsed_ms' => (hrtime(true)-$started)/1e6,
        'markets' => $markets, 'available_counts' => $available,
        'has_data' => array_sum($available) > 0,
        'all_markets_available' => min($available) > 0,
    ];
}
