<?php

namespace App\Services;

use App\Models\AvisPoint;
use App\Models\PointFraicheur;
use Illuminate\Contracts\Pagination\LengthAwarePaginator;

/**
 * Service pour la gestion des Avis sur les Points de Fraîcheur.
 */
class AvisPointService
{
    public function __construct(private AvisSentimentService $sentimentService)
    {
    }

    /**
     * Retourne les avis paginés (pour l'admin ou pour un point donné).
     */
    public function getPaginated(array $filters = [], int $perPage = 15): LengthAwarePaginator
    {
        $query = AvisPoint::with(['user', 'pointFraicheur']);

        if (!empty($filters['point_fraicheur_id'])) {
            $query->where('point_fraicheur_id', $filters['point_fraicheur_id']);
        }

        if (!empty($filters['note'])) {
            $query->where('note', $filters['note']);
        }

        if (!empty($filters['sentiment'])) {
            if ($filters['sentiment'] === 'incoherent') {
                $query->where('sentiment_incoherent', true);
            } elseif ($filters['sentiment'] === 'non_analyse') {
                $query->whereNull('sentiment')->whereNotNull('commentaire')->where('commentaire', '!=', '');
            } else {
                $query->where('sentiment', $filters['sentiment']);
            }
        }

        if (!empty($filters['search'])) {
            $s = $filters['search'];
            $query->where(function ($q) use ($s) {
                $q->where('commentaire', 'like', "%{$s}%")
                  ->orWhereHas('user', function ($sub) use ($s) {
                      $sub->where('nom', 'like', "%{$s}%")
                          ->orWhere('prenom', 'like', "%{$s}%")
                          ->orWhere('email', 'like', "%{$s}%");
                  })
                  ->orWhereHas('pointFraicheur', function ($sub) use ($s) {
                      $sub->where('nom', 'like', "%{$s}%");
                  });
            });
        }

        return $query->orderByDesc('date_avis')->paginate($perPage)->withQueryString();
    }

    /**
     * Crée un avis point.
     */
    public function create(array $data): AvisPoint
    {
        $avis = AvisPoint::create($data);
        $this->sentimentService->analyze($avis);

        return $avis;
    }

    /**
     * Met à jour un avis.
     */
    public function update(AvisPoint $avis, array $data): bool
    {
        $avis->fill($data);
        $mustReanalyze = $avis->isDirty(['commentaire', 'note']);
        $saved = $avis->save();

        if ($saved && $mustReanalyze) {
            $this->sentimentService->analyze($avis);
        }

        return $saved;
    }

    /**
     * Répartition des sentiments détectés par le modèle ML.
     */
    public function sentimentStats(?int $pointId = null): array
    {
        $query = AvisPoint::query()->when($pointId, fn ($q) => $q->where('point_fraicheur_id', $pointId));

        $counts = (clone $query)->whereNotNull('sentiment')
            ->selectRaw('sentiment, COUNT(*) as total')
            ->groupBy('sentiment')
            ->pluck('total', 'sentiment');

        $analyzed = (int) $counts->sum();

        return [
            'positif'     => (int) ($counts['positif'] ?? 0),
            'neutre'      => (int) ($counts['neutre'] ?? 0),
            'negatif'     => (int) ($counts['negatif'] ?? 0),
            'analyses'    => $analyzed,
            'incoherents' => (clone $query)->where('sentiment_incoherent', true)->count(),
            'pct_positif' => $analyzed ? (int) round(($counts['positif'] ?? 0) * 100 / $analyzed) : null,
        ];
    }

    /**
     * Supprime un avis.
     */
    public function delete(AvisPoint $avis): bool
    {
        return $avis->delete();
    }

    /**
     * Vérifie si un user a déjà laissé un avis sur un point.
     */
    public function userHasAvis(int $userId, int $pointId): bool
    {
        return AvisPoint::where('user_id', $userId)
            ->where('point_fraicheur_id', $pointId)
            ->exists();
    }

    /**
     * Retourne l'avis d'un user sur un point (ou null).
     */
    public function getUserAvis(int $userId, int $pointId): ?AvisPoint
    {
        return AvisPoint::where('user_id', $userId)
            ->where('point_fraicheur_id', $pointId)
            ->first();
    }
}
