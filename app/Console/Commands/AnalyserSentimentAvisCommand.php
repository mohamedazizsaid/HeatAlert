<?php

namespace App\Console\Commands;

use App\Models\AvisPoint;
use App\Services\AvisSentimentService;
use Illuminate\Console\Command;

class AnalyserSentimentAvisCommand extends Command
{
    protected $signature = 'avis:analyser-sentiment {--all : Ré-analyser aussi les avis déjà analysés}';

    protected $description = 'Analyse le sentiment des avis sur les points de fraîcheur via le modèle ML';

    public function handle(AvisSentimentService $service): int
    {
        $query = AvisPoint::query()->whereNotNull('commentaire')->where('commentaire', '!=', '');
        if (!$this->option('all')) {
            $query->whereNull('sentiment');
        }

        $total = (clone $query)->count();
        if ($total === 0) {
            $this->info('Aucun avis à analyser.');
            return self::SUCCESS;
        }

        $analyzed = 0;
        $query->orderBy('id')->chunkById(200, function ($chunk) use ($service, &$analyzed) {
            $analyzed += $service->analyzeMany($chunk);
        });

        if ($analyzed < $total) {
            $this->warn("{$analyzed}/{$total} avis analysés. Le service ML (port 8001) est-il démarré ?");
            return self::FAILURE;
        }

        $this->info("✅ {$analyzed} avis analysés.");
        return self::SUCCESS;
    }
}
