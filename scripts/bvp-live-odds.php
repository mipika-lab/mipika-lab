<?php
declare(strict_types=1);
require_once __DIR__.'/bvp-odds-adapter.php';

// Caller must supply an installed BVP autoloader and confirm source permission.
function fetchBvpLiveOdds(string $date, int $venue, int $race): array {
    $client = Symfony\Component\HttpClient\HttpClient::create([
        'timeout' => 8.0,
        'max_duration' => 12.0,
        'max_redirects' => 0,
    ]);
    $guarded = new Symfony\Component\HttpClient\NoPrivateNetworkHttpClient($client);
    $browser = new Symfony\Component\BrowserKit\HttpBrowser($guarded);
    $scraper = new BVP\Scraper\Scraper(httpBrowser: $browser);
    return collectBvpOdds(
        static fn(string $d, int $v, int $r): array => $scraper->scrapeOdds($d, $v, $r),
        $date, $venue, $race
    );
}
