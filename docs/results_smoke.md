<!-- fichier produit par scripts/aggregate.py --mode smoke, ne pas modifier a la main -->
### Resultats mode `smoke` (smoke, machine non dédiée, N=1, non représentatif)

> **Attention : smoke, machine non dédiée, N=1, non représentatif.** Durees de 10 s, une seule repetition, machine partagee avec d'autres builds pendant les mesures. Ces chiffres valident seulement la chaine de mesure ; ils ne permettent aucune conclusion sur les frameworks.

Machine : Intel(R) Core(TM) i7-10510U CPU @ 1.80GHz, 8 threads logiques, 16135 Mo de RAM, Microsoft Windows 11 Pro 10.0.26300. Docker 29.2.0 (8 CPU et 7816 Mo visibles par la VM Docker).

Colonnes : latences en ms ; debit en requetes/s ; CPU en % de la limite de 0,5 CPU (100 % = limite atteinte) ; memoire en Mo ; valeurs = mediane des repetitions (N indique).

#### Scenario lecture (GET /api/products) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | N | Moy | Med | P90 | P95 | P99 | Debit | Err % | CPU moy | CPU max | Mem moy | Mem pic | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | 1 | 914.8 | 840.0 | 1498.0 | 1613.6 | 2083.6 | 10.5 | 0.00 | 63.0 | 124.6 | 209.6 | 209.8 | ECHEC |
| Spring | 50 | 1 | 5663.5 | 5451.0 | 8728.8 | 10007.2 | 10744.8 | 7.3 | 0.00 | 62.0 | 122.5 | 216.1 | 216.6 | ECHEC |
| Spring | 100 | 1 | 16009.3 | 21002.0 | 26367.8 | 27393.4 | 29278.9 | 5.1 | 0.00 | 114.5 | 151.8 | 223.4 | 229.3 | ECHEC |
| Spring | 200 | 1 | 16275.3 | 16250.0 | 30004.0 | 30007.0 | 30015.4 | 7.2 | 15.47 | 81.2 | 124.9 | 234.7 | 244.5 | ECHEC |
| Express | 10 | 1 | 208.8 | 193.0 | 322.4 | 392.5 | 691.7 | 47.1 | 0.00 | 69.1 | 127.7 | 40.2 | 41.2 | ECHEC |
| Express | 50 | 1 | 1116.7 | 633.5 | 2246.5 | 4842.5 | 7648.1 | 40.6 | 0.00 | 68.5 | 137.0 | 31.0 | 31.1 | ECHEC |
| Express | 100 | 1 | 2586.6 | 927.0 | 8446.6 | 8877.8 | 9113.5 | 32.3 | 0.00 | 91.9 | 134.4 | 32.9 | 34.4 | ECHEC |
| Express | 200 | 1 | 3454.0 | 1509.0 | 8570.9 | 8804.5 | 8995.3 | 43.9 | 0.00 | 0.0 | 0.0 | 31.4 | 31.4 | ECHEC |
| Laravel | 10 | 1 | 699.8 | 689.0 | 1042.0 | 1122.2 | 1350.3 | 13.9 | 0.00 | 68.9 | 137.5 | 83.8 | 84.0 | ECHEC |
| Laravel | 50 | 1 | 2734.0 | 2865.0 | 3619.3 | 3794.7 | 4285.3 | 15.5 | 0.00 | 78.2 | 122.4 | 84.1 | 84.7 | ECHEC |
| Laravel | 100 | 1 | 4533.9 | 5309.0 | 5790.4 | 5885.2 | 5987.5 | 16.9 | 0.00 | 55.9 | 111.6 | 84.6 | 85.6 | ECHEC |
| Laravel | 200 | 1 | 7934.6 | 8574.0 | 12019.6 | 12633.5 | 13786.9 | 16.7 | 0.00 | 115.2 | 119.5 | 82.7 | 84.4 | ECHEC |
| Artisan* | 10 | 1 | 461.7 | 423.5 | 689.6 | 724.7 | 816.6 | 20.7 | 0.00 | 70.2 | 107.5 | 63.0 | 63.2 | ECHEC |
| Artisan* | 50 | 1 | 2251.2 | 2181.0 | 3216.7 | 3321.3 | 3454.2 | 19.9 | 0.00 | 104.0 | 125.2 | 63.3 | 63.7 | ECHEC |
| Artisan* | 100 | 1 | 4630.8 | 5579.0 | 6479.4 | 6604.6 | 6894.0 | 16.4 | 0.00 | 76.1 | 114.2 | 63.3 | 63.6 | ECHEC |
| Artisan* | 200 | 1 | 7903.9 | 8042.5 | 12015.5 | 13703.8 | 13921.5 | 18.1 | 0.00 | 71.9 | 104.2 | 63.2 | 63.3 | ECHEC |

Seuils du verdict : 10 utilisateurs, moy < 200 ms, aucun 5xx ; 50 utilisateurs, moy < 300 ms, erreurs < 1 % ; 100 utilisateurs, moy < 500 ms, erreurs < 2 % (indicatif) ; 200 utilisateurs, moy < 500 ms, erreurs < 2 %. CPU moy et max : docker stats. *Artisan = Laravel sur php artisan serve (serveur de dev).

#### Scenario ecriture (POST puis PUT puis DELETE) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | N | Moy | Med | P90 | P95 | P99 | Debit | Err % | CPU moy | CPU max | Mem moy | Mem pic | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | 1 | 6488.4 | 6527.5 | 9164.5 | 9180.5 | 9219.3 | 1.5 | 0.00 | 62.5 | 124.4 | 239.6 | 239.9 | ECHEC |
| Spring | 50 | 1 | 7273.2 | 7002.0 | 11881.0 | 13126.0 | 16043.7 | 5.2 | 0.00 | 84.6 | 130.8 | 246.3 | 248.1 | ECHEC |
| Spring | 100 | 1 | 7958.2 | 7505.0 | 13078.8 | 13414.8 | 15252.1 | 9.0 | 0.00 | 95.4 | 143.2 | 249.6 | 254.3 | ECHEC |
| Spring | 200 | 1 | 14927.6 | 15400.0 | 23472.6 | 24516.0 | 25359.0 | 8.2 | 0.00 | 121.0 | 131.9 | 255.6 | 257.6 | ECHEC |
| Express | 10 | 1 | 379.1 | 325.5 | 659.9 | 842.8 | 1033.8 | 25.4 | 0.00 | 87.8 | 129.3 | 31.8 | 32.0 | ECHEC |
| Express | 50 | 1 | 1693.0 | 1699.0 | 2349.0 | 2560.0 | 2718.9 | 27.0 | 0.00 | 0.0 | 0.0 | 31.4 | 31.4 | ECHEC |
| Express | 100 | 1 | 2897.2 | 2536.0 | 4534.3 | 6805.7 | 7913.1 | 27.5 | 0.00 | 53.6 | 107.3 | 31.9 | 32.1 | ECHEC |
| Express | 200 | 1 | 4858.0 | 4406.5 | 9119.0 | 9189.0 | 9296.2 | 33.4 | 0.00 | 76.5 | 122.6 | 34.3 | 35.8 | ECHEC |
| Laravel | 10 | 1 | 636.9 | 583.0 | 1019.8 | 1208.8 | 1441.5 | 15.1 | 0.00 | 54.1 | 108.1 | 80.3 | 80.7 | ECHEC |
| Laravel | 50 | 1 | 3396.7 | 3426.5 | 4183.9 | 4345.6 | 4524.3 | 12.2 | 0.00 | 83.4 | 126.1 | 80.1 | 81.7 | ECHEC |
| Laravel | 100 | 1 | 6930.3 | 7992.0 | 9632.4 | 9901.9 | 10434.2 | 10.3 | 0.00 | 85.8 | 138.2 | 80.6 | 81.6 | ECHEC |
| Laravel | 200 | 1 | 11429.5 | 12851.5 | 16207.4 | 16520.6 | 16695.7 | 10.8 | 0.00 | 102.4 | 148.8 | 81.6 | 83.4 | ECHEC |
| Artisan* | 10 | 1 | 677.3 | 591.0 | 1259.0 | 1343.8 | 1430.5 | 13.9 | 0.00 | 65.4 | 102.0 | 64.9 | 65.4 | ECHEC |
| Artisan* | 50 | 1 | 3675.8 | 3659.5 | 5101.0 | 5484.2 | 5602.9 | 11.5 | 0.00 | 65.2 | 101.5 | 64.9 | 65.2 | ECHEC |
| Artisan* | 100 | 1 | 6268.6 | 6972.0 | 7753.2 | 8012.9 | 8138.7 | 11.5 | 0.00 | 73.4 | 105.8 | 65.2 | 65.4 | ECHEC |
| Artisan* | 200 | 1 | 7690.5 | 8390.0 | 14095.6 | 15099.3 | 15313.3 | 18.1 | 0.00 | 73.2 | 103.1 | 65.4 | 65.8 | ECHEC |

Seuils du verdict : 10 utilisateurs, moy < 200 ms, aucun 5xx ; 50 utilisateurs, moy < 300 ms, erreurs < 1 % ; 100 utilisateurs, moy < 500 ms, erreurs < 2 % (indicatif) ; 200 utilisateurs, moy < 500 ms, erreurs < 2 %. CPU moy et max : docker stats. *Artisan = Laravel sur php artisan serve (serveur de dev).

#### Detail par type de requete (scenario ecriture) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | Requete | Echantillons | Moy | P95 | P99 | Debit | Erreurs % | Verdict |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | POST | 10 | 3962.7 | 4381.4 | 4449.1 | 0.7 | 0.00 | ECHEC |
| Spring | 10 | PUT | 10 | 9014.2 | 9206.0 | 9224.4 | 0.7 | 0.00 | ECHEC |
| Spring | 50 | DELETE | 17 | 11212.5 | 13088.6 | 13132.1 | 0.8 | 0.00 | ECHEC |
| Spring | 50 | POST | 50 | 6170.6 | 11017.3 | 15324.8 | 2.4 | 0.00 | ECHEC |
| Spring | 50 | PUT | 39 | 6969.5 | 13498.7 | 15783.9 | 1.9 | 0.00 | ECHEC |
| Spring | 100 | DELETE | 3 | 6826.3 | 7404.1 | 7476.8 | 0.2 | 0.00 | ECHEC |
| Spring | 100 | POST | 100 | 8107.5 | 13512.4 | 15373.2 | 5.9 | 0.00 | ECHEC |
| Spring | 100 | PUT | 50 | 7727.4 | 10922.1 | 12493.9 | 2.9 | 0.00 | ECHEC |
| Spring | 200 | POST | 200 | 15596.0 | 24556.4 | 25415.9 | 7.3 | 0.00 | ECHEC |
| Spring | 200 | PUT | 25 | 9580.3 | 17541.2 | 17705.0 | 0.9 | 0.00 | ECHEC |
| Express | 10 | DELETE | 77 | 318.8 | 546.8 | 812.3 | 8.0 | 0.00 | ECHEC |
| Express | 10 | POST | 87 | 381.4 | 692.3 | 849.1 | 9.1 | 0.00 | ECHEC |
| Express | 10 | PUT | 80 | 434.6 | 1030.0 | 1187.7 | 8.3 | 0.00 | ECHEC |
| Express | 50 | DELETE | 50 | 1114.1 | 1404.2 | 1534.1 | 5.9 | 0.00 | ECHEC |
| Express | 50 | POST | 100 | 1924.3 | 2687.1 | 2739.6 | 11.7 | 0.00 | ECHEC |
| Express | 50 | PUT | 81 | 1765.0 | 2061.0 | 2142.6 | 9.5 | 0.00 | ECHEC |
| Express | 100 | DELETE | 72 | 1739.3 | 2320.2 | 2424.3 | 5.9 | 0.00 | ECHEC |
| Express | 100 | POST | 155 | 3532.2 | 7424.0 | 7974.4 | 12.7 | 0.00 | ECHEC |
| Express | 100 | PUT | 107 | 2756.3 | 3907.0 | 3998.1 | 8.8 | 0.00 | ECHEC |
| Express | 200 | DELETE | 51 | 1754.4 | 3012.5 | 3117.5 | 4.1 | 0.00 | ECHEC |
| Express | 200 | POST | 243 | 6254.9 | 9225.9 | 9318.0 | 19.5 | 0.00 | ECHEC |
| Express | 200 | PUT | 122 | 3372.9 | 4950.9 | 5009.9 | 9.8 | 0.00 | ECHEC |
| Laravel | 10 | DELETE | 49 | 535.7 | 963.8 | 1180.6 | 4.7 | 0.00 | ECHEC |
| Laravel | 10 | POST | 57 | 720.9 | 1292.0 | 1556.4 | 5.5 | 0.00 | ECHEC |
| Laravel | 10 | PUT | 51 | 640.4 | 1132.0 | 1369.0 | 4.9 | 0.00 | ECHEC |
| Laravel | 50 | DELETE | 48 | 3222.2 | 3812.5 | 3939.2 | 3.8 | 0.00 | ECHEC |
| Laravel | 50 | POST | 54 | 2961.4 | 3935.6 | 4430.3 | 4.3 | 0.00 | ECHEC |
| Laravel | 50 | PUT | 50 | 4034.2 | 4406.1 | 4576.8 | 4.0 | 0.00 | ECHEC |
| Laravel | 100 | DELETE | 10 | 9498.8 | 10012.2 | 10013.6 | 0.5 | 0.00 | ECHEC |
| Laravel | 100 | POST | 100 | 5249.3 | 8304.9 | 8628.6 | 5.3 | 0.00 | ECHEC |
| Laravel | 100 | PUT | 85 | 8605.7 | 10074.2 | 10722.4 | 4.5 | 0.00 | ECHEC |
| Laravel | 200 | DELETE | 5 | 16515.2 | 16704.2 | 16706.4 | 0.2 | 0.00 | ECHEC |
| Laravel | 200 | POST | 200 | 10078.9 | 15835.6 | 16140.7 | 7.7 | 0.00 | ECHEC |
| Laravel | 200 | PUT | 77 | 14607.4 | 16684.0 | 16822.0 | 3.0 | 0.00 | ECHEC |
| Artisan* | 10 | DELETE | 49 | 714.0 | 1347.6 | 1417.1 | 4.6 | 0.00 | ECHEC |
| Artisan* | 10 | POST | 50 | 654.9 | 1147.9 | 1300.2 | 4.7 | 0.00 | ECHEC |
| Artisan* | 10 | PUT | 50 | 663.7 | 1369.8 | 1437.6 | 4.7 | 0.00 | ECHEC |
| Artisan* | 50 | DELETE | 36 | 2397.1 | 3045.5 | 3239.1 | 3.0 | 0.00 | ECHEC |
| Artisan* | 50 | POST | 50 | 4236.6 | 5554.6 | 5606.9 | 4.2 | 0.00 | ECHEC |
| Artisan* | 50 | PUT | 50 | 4035.7 | 5233.1 | 5481.7 | 4.2 | 0.00 | ECHEC |
| Artisan* | 100 | DELETE | 10 | 7124.6 | 7664.0 | 7728.8 | 0.6 | 0.00 | ECHEC |
| Artisan* | 100 | POST | 100 | 5491.7 | 8051.5 | 8136.4 | 5.9 | 0.00 | ECHEC |
| Artisan* | 100 | PUT | 85 | 7081.8 | 7970.4 | 8134.9 | 5.0 | 0.00 | ECHEC |
| Artisan* | 200 | DELETE | 28 | 9262.4 | 11224.1 | 14200.7 | 1.5 | 0.00 | ECHEC |
| Artisan* | 200 | POST | 200 | 7116.6 | 15257.1 | 15332.4 | 10.7 | 0.00 | ECHEC |
| Artisan* | 200 | PUT | 110 | 8333.8 | 14605.1 | 14969.0 | 5.9 | 0.00 | ECHEC |

#### Controles : injecteur JMeter, MySQL, etat de la base, logs (smoke, machine non dédiée, N=1, non représentatif)

| API | Scen. | Users | JMeter moy (% hote) | JMeter max | Hote moy (%) | API cgroup (% limite) | MySQL (% coeur) | Lignes apres | Lignes attendues | ERROR | OOM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | crud | 10 | 2.5 | 11.8 | 100.0 | 99.0 | 2.7 | 13 | 13 | 0 | non |
| Spring | crud | 50 | 2.8 | 12.4 | 100.0 | 96.9 | 18.1 | 36 | 36 | 0 | non |
| Spring | crud | 100 | 3.6 | 14.4 | 100.0 | 99.2 | 30.5 | 100 | 100 | 0 | non |
| Spring | crud | 200 | 4.5 | 31.8 | 100.0 | 100.3 | 20.2 | 203 | 203 | 0 | non |
| Express | crud | 10 | 7.4 | 24.7 | 100.0 | 52.9 | 37.9 | 13 | 13 | 0 | non |
| Express | crud | 50 | 10.8 | 30.3 | 100.0 | 50.0 | 78.1 | 53 | 53 | 0 | non |
| Express | crud | 100 | 5.1 | 9.3 | 100.0 | 96.5 | 21.2 | 86 | 86 | 0 | non |
| Express | crud | 200 | 7.8 | 17.0 | 100.0 | 98.4 | 32.6 | 195 | 195 | 0 | non |
| Laravel | crud | 10 | 4.8 | 14.1 | 97.1 | 73.0 | 26.9 | 11 | 11 | 0 | non |
| Laravel | crud | 50 | 4.7 | 14.2 | 100.0 | 85.3 | 34.9 | 9 | 9 | 0 | non |
| Laravel | crud | 100 | 3.8 | 15.2 | 100.0 | 98.1 | 30.0 | 93 | 93 | 0 | non |
| Laravel | crud | 200 | 3.6 | 14.8 | 100.0 | 100.8 | 45.7 | 198 | 198 | 0 | non |
| Artisan* | crud | 10 | 5.6 | 16.9 | 92.5 | 94.9 | 33.8 | 4 | 4 | 0 | non |
| Artisan* | crud | 50 | 4.3 | 13.3 | 96.5 | 92.9 | 20.7 | 17 | 17 | 0 | non |
| Artisan* | crud | 100 | 3.5 | 12.3 | 97.2 | 82.2 | 30.8 | 93 | 93 | 0 | non |
| Artisan* | crud | 200 | 4.6 | 15.2 | 89.9 | 86.7 | 34.2 | 175 | 175 | 0 | non |
| Spring | read | 10 | 4.0 | 12.8 | 99.8 | 66.9 | 29.9 | 3 | 3 | 0 | non |
| Spring | read | 50 | 9.0 | 52.7 | 97.9 | 68.8 | 3.0 | 3 | 3 | 0 | non |
| Spring | read | 100 | 2.2 | 14.8 | 99.9 | 100.8 | 5.7 | 3 | 3 | 0 | non |
| Spring | read | 200 | 2.6 | 19.9 | 100.0 | 87.8 | 25.0 | 3 | 3 | 0 | non |
| Express | read | 10 | 4.9 | 10.1 | 100.0 | 79.6 | 4.8 | 3 | 3 | 0 | non |
| Express | read | 50 | 4.5 | 6.0 | 100.0 | 51.8 | 26.6 | 3 | 3 | 0 | non |
| Express | read | 100 | 6.0 | 15.2 | 100.0 | 90.7 | 7.2 | 3 | 3 | 0 | non |
| Express | read | 200 | 10.5 | 20.0 | 100.0 | 46.8 | 6.5 | 3 | 3 | 0 | non |
| Laravel | read | 10 | 4.4 | 10.2 | 100.0 | 79.0 | 26.7 | 3 | 3 | 0 | non |
| Laravel | read | 50 | 4.0 | 10.3 | 100.0 | 87.1 | 12.8 | 3 | 3 | 0 | non |
| Laravel | read | 100 | 4.7 | 19.5 | 99.7 | 98.6 | 30.6 | 3 | 3 | 0 | non |
| Laravel | read | 200 | 5.2 | 26.6 | 98.9 | 100.4 | 37.5 | 3 | 3 | 0 | non |
| Artisan* | read | 10 | 4.0 | 7.7 | 90.8 | 98.9 | 16.5 | 3 | 3 | 0 | non |
| Artisan* | read | 50 | 4.6 | 11.3 | 95.1 | 96.6 | 14.5 | 3 | 3 | 0 | non |
| Artisan* | read | 100 | 4.4 | 14.0 | 97.2 | 97.3 | 11.5 | 3 | 3 | 0 | non |
| Artisan* | read | 200 | 3.5 | 9.8 | 93.7 | 101.8 | 9.9 | 3 | 3 | 0 | non |

Lignes attendues = 3 + POST reussis - DELETE reussis : en fin de test le planificateur JMeter interrompt des chaines POST, PUT, DELETE en cours, il reste donc des lignes. Si les deux colonnes sont egales, aucune ligne n'a ete perdue ni dupliquee. La base est remise a 3 lignes apres chaque test. CPU API cgroup = compteur usage_usec du conteneur sur la fenetre du test (valeur exacte, contrairement a docker stats qui peut depasser 100 % de la limite) ; n/d si non releve.

#### Temps jusqu'a l'etat healthy apres demarrage du conteneur (smoke, machine non dédiée, N=1, non représentatif)

| Framework | Mesures | Mediane (s) | Min (s) | Max (s) |
|---|---:|---:|---:|---:|
| express | 1 | 12 | 12 | 12 |
| laravel | 1 | 20 | 20 | 20 |
| laravel_artisan | 1 | 12 | 12 | 12 |
| spring | 1 | 258 | 258 | 258 |

Resolution : 1 s (sondage de docker inspect), intervalle du healthcheck : 5 s, donc la valeur surestime le demarrage reel de 0 a 5 s.

