<?php

namespace Database\Seeders;

use App\Models\AvisPoint;
use App\Models\PointFraicheur;
use App\Models\User;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\Hash;

/**
 * Avis de démonstration variés (positifs, neutres, négatifs, incohérents) pour
 * tester le modèle ML de sentiment. Lancer ensuite : php artisan avis:analyser-sentiment
 */
class AvisPointDemoSeeder extends Seeder
{
    public function run(): void
    {
        $citoyens = collect([
            ['prenom' => 'Sarra',  'nom' => 'Ben Ali'],
            ['prenom' => 'Youssef', 'nom' => 'Trabelsi'],
            ['prenom' => 'Amira',  'nom' => 'Gharbi'],
            ['prenom' => 'Karim',  'nom' => 'Jaziri'],
        ])->map(fn ($c, $i) => User::updateOrCreate(
            ['email' => 'citoyen' . ($i + 1) . '@heatalert.tn'],
            $c + [
                'password'          => Hash::make('password'),
                'role'              => User::ROLE_USER,
                'date_inscription'  => now(),
                'email_verified_at' => now(),
            ]
        ));

        $avis = [
            [5, 'Salle très bien climatisée et personnel adorable, un vrai refuge pendant la canicule !'],
            [4, 'Beaucoup d\'ombre et des bancs, les enfants ont adoré la fontaine.'],
            [1, 'Clim en panne depuis trois jours, il fait plus chaud dedans que dehors. Inadmissible.'],
            [2, 'Toilettes sales et poubelles qui débordent, personne ne nettoie.'],
            [3, 'Endroit correct, sans plus. Il faut apporter sa bouteille d\'eau.'],
            [3, 'Ouvert de 8h à 18h, assez fréquenté l\'après-midi.'],
            [5, 'Fermé alors que c\'était indiqué ouvert, et le gardien était désagréable.'], // incohérent
            [1, 'Super endroit, très frais et propre, je recommande vivement !'],            // incohérent
            [4, 'Bahi barcha, accueil chaleureux et eau fraîche offerte.'],
            [2, 'Mouch behi, aucune ombre et la fontaine ne marche pas.'],
            [5, 'Propre, calme et accessible en fauteuil roulant, bravo à la municipalité.'],
            [3, 'Pas mal mais trop de monde le week-end.'],
        ];

        $points = PointFraicheur::orderBy('id')->get();
        if ($points->isEmpty()) {
            return;
        }

        $i = 0;
        foreach ($points as $point) {
            foreach ($citoyens as $user) {
                if (!isset($avis[$i])) {
                    break 2;
                }
                [$note, $commentaire] = $avis[$i++];
                AvisPoint::updateOrCreate(
                    ['user_id' => $user->id, 'point_fraicheur_id' => $point->id],
                    [
                        'note'        => $note,
                        'commentaire' => $commentaire,
                        'date_avis'   => now()->subDays($i)->toDateString(),
                    ]
                );
            }
        }

        $this->command?->info("✅ {$i} avis de démonstration créés (comptes citoyen1..4@heatalert.tn / password).");
    }
}
