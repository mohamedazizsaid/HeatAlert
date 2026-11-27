<?php

namespace App\Services;

use App\Models\AvisPoint;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;

/**
 * Analyse le sentiment des commentaires d'avis via le microservice ML (FastAPI).
 *
 * L'analyse ne doit jamais bloquer la publication d'un avis : si le service ML est
 * indisponible, l'avis est enregistré sans sentiment et pourra être analysé plus tard
 * avec la commande `php artisan avis:analyser-sentiment`.
 */
class AvisSentimentService
{
    private const BATCH_SIZE = 100;

    /**
     * Analyse un avis et enregistre le résultat. Retourne false si l'analyse a échoué.
     */
    public function analyze(AvisPoint $avis): bool
    {
        if (blank($avis->commentaire)) {
            $this->clear($avis);
            return true;
        }

        return $this->analyzeMany(collect([$avis])) === 1;
    }

    /**
     * Analyse plusieurs avis par lots. Retourne le nombre d'avis analysés.
     */
    public function analyzeMany(Collection $avisList): int
    {
        $analyzed = 0;

        $withComment = $avisList->filter(fn (AvisPoint $a) => filled($a->commentaire));
        $avisList->reject(fn (AvisPoint $a) => filled($a->commentaire))->each(fn ($a) => $this->clear($a));

        foreach ($withComment->chunk(self::BATCH_SIZE) as $chunk) {
            $response = $this->callService($chunk);
            if ($response === null) {
                break;
            }

            $byId = $chunk->keyBy('id');
            $modelVersion = (string) ($response['model_version'] ?? 'inconnu');

            foreach ($response['results'] ?? [] as $result) {
                $avis = $byId->get($result['id'] ?? null);
                if (!$avis || !in_array($result['label'] ?? null, ['positif', 'neutre', 'negatif'], true)) {
                    continue;
                }

                // saveQuietly : ne pas déclencher de nouvelle analyse en boucle.
                $avis->forceFill([
                    'sentiment'                    => $result['label'],
                    'sentiment_confiance'          => (float) $result['confidence'],
                    'sentiment_incoherent'         => (bool) ($result['incoherent'] ?? false),
                    'sentiment_incoherence_raison' => $result['incoherence_reason'] ?? null,
                    'sentiment_model_version'      => $modelVersion,
                    'sentiment_analyse_le'         => now(),
                ])->saveQuietly();
                $analyzed++;
            }
        }

        return $analyzed;
    }

    private function callService(Collection $chunk): ?array
    {
        $url = rtrim((string) config('services.heatalert_ml.url'), '/') . '/predict/sentiment';
        $request = Http::acceptJson()->timeout((int) config('services.heatalert_ml.timeout', 5));

        if ($token = config('services.heatalert_ml.token')) {
            $request = $request->withToken($token);
        }

        $payload = [
            'items' => $chunk->map(fn (AvisPoint $a) => [
                'id'          => $a->id,
                'commentaire' => mb_substr(trim($a->commentaire), 0, 2000),
                'note'        => $a->note,
            ])->values()->all(),
        ];

        try {
            $response = $request->post($url, $payload);
        } catch (ConnectionException) {
            Log::warning('Service ML de sentiment indisponible', ['avis_ids' => $chunk->pluck('id')->all()]);
            return null;
        }

        if ($response->failed()) {
            Log::warning('Le service ML de sentiment a retourné une erreur', [
                'status' => $response->status(),
                'detail' => $response->json('detail'),
            ]);
            return null;
        }

        return $response->json();
    }

    private function clear(AvisPoint $avis): void
    {
        if ($avis->sentiment === null && !$avis->sentiment_incoherent) {
            return;
        }

        $avis->forceFill([
            'sentiment'                    => null,
            'sentiment_confiance'          => null,
            'sentiment_incoherent'         => false,
            'sentiment_incoherence_raison' => null,
            'sentiment_model_version'      => null,
            'sentiment_analyse_le'         => null,
        ])->saveQuietly();
    }
}
