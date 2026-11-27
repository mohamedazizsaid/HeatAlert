<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('avis_points', function (Blueprint $table) {
            // Résultat du modèle ML d'analyse de sentiment (ml-service /predict/sentiment)
            $table->enum('sentiment', ['positif', 'neutre', 'negatif'])->nullable()->after('commentaire');
            $table->decimal('sentiment_confiance', 5, 4)->nullable()->after('sentiment');
            $table->boolean('sentiment_incoherent')->default(false)->after('sentiment_confiance');
            $table->string('sentiment_incoherence_raison')->nullable()->after('sentiment_incoherent');
            $table->string('sentiment_model_version')->nullable()->after('sentiment_incoherence_raison');
            $table->timestamp('sentiment_analyse_le')->nullable()->after('sentiment_model_version');

            $table->index('sentiment');
        });
    }

    public function down(): void
    {
        Schema::table('avis_points', function (Blueprint $table) {
            $table->dropIndex(['sentiment']);
            $table->dropColumn([
                'sentiment',
                'sentiment_confiance',
                'sentiment_incoherent',
                'sentiment_incoherence_raison',
                'sentiment_model_version',
                'sentiment_analyse_le',
            ]);
        });
    }
};
