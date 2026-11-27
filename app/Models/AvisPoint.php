<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class AvisPoint extends Model
{
    use HasFactory;

    protected $table = 'avis_points';

    protected $fillable = [
        'note', 'commentaire', 'date_avis',
        'user_id', 'point_fraicheur_id',
    ];

    protected $casts = [
        'note'                 => 'integer',
        'date_avis'            => 'date',
        'sentiment_confiance'  => 'float',
        'sentiment_incoherent' => 'boolean',
        'sentiment_analyse_le' => 'datetime',
    ];

    /**
     * Libellé, couleur et icône du sentiment détecté par le modèle ML.
     */
    public function sentimentBadge(): ?array
    {
        return match ($this->sentiment) {
            'positif' => ['label' => 'Positif', 'color' => '#16a34a', 'bg' => '#dcfce7', 'icon' => 'fa-face-smile'],
            'neutre'  => ['label' => 'Neutre',  'color' => '#64748b', 'bg' => '#f1f5f9', 'icon' => 'fa-face-meh'],
            'negatif' => ['label' => 'Négatif', 'color' => '#dc2626', 'bg' => '#fee2e2', 'icon' => 'fa-face-frown'],
            default   => null,
        };
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    public function pointFraicheur(): BelongsTo
    {
        return $this->belongsTo(PointFraicheur::class, 'point_fraicheur_id');
    }
}
