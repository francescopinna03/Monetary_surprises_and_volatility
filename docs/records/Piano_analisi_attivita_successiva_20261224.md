# Piano di analisi: attività successiva agli annunci monetari

Stato: bozza dell'11 novembre 2026, confermata il 24 dicembre 2026 prima delle stime. Riguarda il solo repository `Monetary_surprises_clone`. Ogni analisi qui descritta è successiva all'apertura dei tre campioni e viene riportata come esplorativa. Il protocollo preregistrato della replica Fed non si estende a nessuno dei test che seguono.

## 1. Scopo

Il piano sostituisce la lettura dei risultati come legge di ampiezza. La domanda diventa quanta attività del titolo decennale, nei venti minuti che seguono la revisione iniziale dei prezzi, sia legata all'annuncio, quanta dipenda dalla dimensione di quella revisione, e quanta comporti un ulteriore spostamento netto dei prezzi.

Il confronto del 9 novembre con i giorni di controllo e le simulazioni del 10 e 11 novembre hanno mostrato due canali che producono la relazione osservata anche in assenza di annunci. Il primo è aritmetico e scompare quando la sorpresa e l'esito sono misurati su finestre disgiunte. Il secondo passa per la persistenza della volatilità e rende ingannevole il confronto fra annunci e controlli a parità di movimento iniziale. Il piano fissa perciò le finestre, le misure e i criteri prima di ricostruire i dati.

## 2. Campioni e giorni di controllo

I campioni sono i comunicati BCE 2000–2012, i comunicati BCE 2013–2025 e i comunicati FOMC 2008–2026, con i calendari certificati già in uso e, per la Fed, il calendario corretto il 5 ottobre.

I giorni di controllo sono i giorni senza annuncio alla stessa ora. Dal riferimento ordinario della Fed vengono esclusi i giorni di pubblicazione dei verbali FOMC e del Beige Book, che restano come due gruppi separati di confronto. L'esclusione attraversa la stima della continuazione, delle scale e degli stati. Le date sono certificate in `Raw/Certification/fomc_minutes_beige_calendar.csv`.

Dal 21 luglio 2022 il comunicato BCE esce alle 14:15 e le pubblicazioni statunitensi delle 8:30 di New York cadono al quindicesimo minuto della finestra. Ogni risultato BCE viene perciò riportato con e senza quelle riunioni.

## 3. Intervalli e misure

Il tempo è misurato in minuti dall'istante del comunicato.

| Intervallo | Minuti | Uso |
|---|---|---|
| Salto | (0, 1] | Revisione del decennale nella diagnostica a tre intervalli |
| Iniziale | (0, 5] | Revisione iniziale del decennale, del biennale e dell'azionario |
| Volatilità iniziale | (1, 5] | Misura locale della varianza del decennale |
| Successivo | (5, 25] | Attività successiva, in quattro blocchi di cinque minuti |

Le revisioni del biennale e dell'azionario sono il rendimento della prima barra a cinque minuti. Quelle del decennale sono costruite dai rendimenti al minuto. L'attività successiva è la somma dei quadrati dei rendimenti al minuto del decennale in ciascun blocco, senza prodotti che attraversino il confine del quinto minuto, e il volume dello stesso blocco. Si aggiungono il rendimento netto successivo e la somma dei valori assoluti dei venti rendimenti.

La continuazione è la previsione dell'attività ordinaria a partire dallo stato precedente al comunicato, stimata sui soli controlli con validazione incrociata per anno, come nei moduli esistenti. L'attività normalizzata di un blocco è il rapporto fra la misura osservata e la sua continuazione.

## 4. Verifiche già eseguite sulla risoluzione dei prezzi

Le verifiche usano aggregati per periodo e non mettono in relazione alcuna misura con le sorprese. Quelle sul Bund sono dell'11 novembre. Quella sul Treasury è del 24 dicembre, prima delle stime.

Giorni di comunicato, minuti dal secondo al quinto:

| Campione e periodo | Comunicati | Deviazione standard mediana al minuto, in tick | Quota con almeno tre tick |
|---|---|---|---|
| BCE 2000–2005 | 95 | 1,50 | 17% |
| BCE 2006–2012 | 83 | 1,66 | 22% |
| BCE 2013–2019 | 64 | 2,12 | 33% |
| BCE 2020–2025 | 48 | 5,96 | 81% |
| Fed 2008–2012 | 33 | 5,26 | 85% |
| Fed 2013–2019 | 54 | 3,98 | 69% |
| Fed 2020–2026 | 49 | 2,78 | 47% |
| Fed, tutto il campione | 136 | 3,94 | 65% |

La simulazione `sim_08` mostra che con una deviazione standard di circa un tick la misura locale sovrastima la varianza fra il 9 e il 90 per cento, mentre a tre tick la distorsione resta sotto l'8 per cento.

## 5. Regola per i prezzi discreti

1. Gli esiti nulli restano nel campione. Le analisi di livello usano medie di rapporti o stimatori definiti in zero. Non si aggiungono costanti al logaritmo.
2. Ogni distribuzione di riferimento è costruita sui giorni di controllo con lo stesso campionamento e lo stesso tick degli annunci.
3. Le correzioni che presuppongono rendimenti continui, cioè la legge chi-quadro della misura locale e le identità sui momenti, si applicano a un campione soltanto se almeno l'80 per cento dei suoi annunci ha una deviazione standard al minuto di almeno tre tick nell'intervallo di volatilità iniziale, e se gli annunci sono almeno cento.
4. Dove la condizione del punto 3 non vale, l'analisi corrispondente non viene eseguita e il campione è riportato come non analizzabile per quella domanda.

La condizione non vale in nessuno dei tre campioni.

## 6. Stimandi

**Livello e profilo temporale.** Per ciascun blocco, il rapporto fra la media dell'attività normalizzata negli annunci e la stessa media nei controlli. Un test congiunto sui quattro blocchi verifica l'assenza di eccesso, un secondo test l'uguaglianza fra primo e ultimo blocco. La regressione dell'eccesso in unità originali sulla continuazione distingue un incremento additivo da uno moltiplicativo. La stessa analisi è ripetuta sul volume e, per la Fed, sui verbali e sul Beige Book. Questo stimando non condiziona sulla revisione iniziale.

**Contenuto direzionale.** Il coefficiente della regressione del rendimento netto successivo sulla revisione iniziale del decennale, con segno, negli annunci e nei controlli, e la loro differenza. Il rapporto fra il valore assoluto del rendimento netto successivo e la somma dei valori assoluti dei venti rendimenti, confrontato fra annunci e controlli entro classi di varianza successiva espressa in tick.

**Dipendenza dalla revisione iniziale.** La pendenza, stimata sui soli annunci, del logaritmo dell'attività normalizzata successiva sul valore assoluto della revisione iniziale, in unità della deviazione standard ordinaria attesa. Viene riportata insieme a tre elementi: il valore che la stessa procedura produce in assenza di risposta, simulato dal riferimento stimato sui controlli con prezzi discretizzati; le stime della verosimiglianza esatta sotto le due formulazioni del rumore, quella in cui il movimento ordinario conserva la legge dei controlli e quella in cui la sua scala segue la varianza successiva realizzata; l'esito della verifica di risoluzione della sezione 8. La differenza fra le pendenze di annunci e controlli è riportata come descrizione e non come stima della risposta.

**Revisione del prezzo e salto di volatilità.** Dove la regola della sezione 5 lo consente, la proiezione a momenti corretti dell'attività successiva sull'energia del salto del primo minuto e sul logaritmo della varianza iniziale. Non viene eseguita, perché la regola non è soddisfatta in nessun campione.

## 7. Ipotesi dichiarate

1. La legge del movimento ordinario e dell'attività ordinaria successiva, condizionata allo stato precedente, è la stessa negli annunci e nei controlli. Le due formulazioni del rumore ne sono due versioni e vengono riportate entrambe.
2. L'innovazione standardizzata del movimento ordinario è indipendente dalla componente d'annuncio.
3. La componente d'annuncio non dipende dalla volatilità di fondo non prevista dallo stato precedente. Le simulazioni mostrano che la violazione di questa ipotesi produce una risposta apparente in ogni replica.
4. Il salto si esaurisce nell'intervallo assegnato. La sensibilità sposta il confine dell'intervallo iniziale da cinque a dieci minuti.

## 8. Verifica di risoluzione prima della stima

Prima di stimare la dipendenza dalla revisione iniziale in un campione, la procedura dichiarata viene simulata usando il riferimento dei controlli e la sola distribuzione marginale della revisione iniziale negli annunci. La stima viene eseguita se il test rifiuta in non più del 10 per cento dei campioni simulati senza risposta, al livello nominale del 5 per cento, e in almeno il 50 per cento dei campioni simulati con la risposta di riferimento. In caso contrario il campione è riportato come non identificato, insieme alla più piccola risposta rilevabile.

La risposta di riferimento è quella che aumenta del 50 per cento la varianza successiva fra il primo e il terzo quartile della revisione iniziale. Le due soglie devono valere sotto entrambe le formulazioni del rumore.

## 9. Inferenza

L'inferenza usa il bootstrap wild con segni estratti per giorno, 4.999 estrazioni. Per le regressioni lineari il bootstrap è ristretto. Per i rapporti fra medie si applica ai punteggi e comprende la stima della continuazione. Si riportano dimensioni degli effetti e intervalli. Dove si vuole concludere che una differenza è piccola si usa un margine di equivalenza dichiarato, con un intervallo al 90 per cento.

## 10. Cosa viene abbandonato

Le coordinate misurate sui venticinque minuti dell'esito come evidenza di una dipendenza dall'ampiezza. L'elasticità strumentata come stima strutturale. La prima versione del modulo a salto latente. L'espressione legge di ampiezza come titolo del risultato.

## 11. Sequenza

1. Verifica di risoluzione sul Treasury a dieci anni e certificazione delle date di verbali e Beige Book. Fatto.
2. Un solo modulo di costruzione dei dati, `confirmation_analysis/later_activity.py`. Fatto e provato su dati simulati.
3. Livello, profilo temporale e contenuto direzionale.
4. Verifica di risoluzione e, dove superata, dipendenza dalla revisione iniziale.

## 12. Scelte confermate il 24 dicembre 2026

| Scelta | Valore |
|---|---|
| Soglia di risoluzione | Tre tick, 80 per cento degli annunci, almeno cento annunci |
| Risposta di riferimento | Aumento del 50 per cento fra primo e terzo quartile |
| Soglie della verifica di risoluzione | Falsi positivi entro il 10 per cento, potenza di almeno il 50 per cento |
| Margine per il coefficiente di continuazione | 0,20, cioè un quinto della revisione iniziale |
| Margine per la risposta | La risposta di riferimento, cioè il 50 per cento fra primo e terzo quartile |
| Comunicati BCE dal luglio 2022 | Inclusi, con ogni risultato riportato anche senza |
| Campione di conferma | Nessuno in questa versione. La Banca d'Inghilterra è esclusa |

I due margini non erano fissati nella bozza di novembre. I valori sono proposti e scritti qui prima delle stime.

## 13. Precisazioni operative, scritte prima delle stime

1. **Completezza.** Una finestra è completa se nessun intervallo senza scambi supera tre minuti. Un minuto senza scambi vale rendimento nullo e volume nullo. La regola è la stessa nei tre campioni e sostituisce quella più severa usata sulla Fed il 27 novembre, che eliminava dai controlli i giorni più tranquilli. Livello e pendenze sono ripetuti anche con le sole finestre senza minuti mancanti.
2. **Continuazione per il livello.** È una media positiva con legame logaritmico, stimata con la perdita QLIKE sui controlli della stessa ora, lasciando fuori un anno alla volta. È definita quando l'esito è zero. I regressori sono quelli dei moduli esistenti.
3. **Continuazione per le pendenze.** È quella in logaritmi dei moduli esistenti. Gli esiti nulli sono esclusi e contati.
4. **Pendenze sulle sorprese del biennale e dell'azionario.** Il test del 27 novembre sulla Fed è esteso alla BCE come descrizione, con la stessa regola di lettura. Il nucleo regge se, per la varianza o per il volume, la pendenza negli annunci è positiva con p sotto 0,05 e la differenza con i controlli, sulla stessa coordinata, è positiva con p sotto 0,05. Si parla di persistenza ordinaria se tutte le differenze hanno p di almeno 0,10. Ogni altro esito è intermedio. Per la BCE 2000–2012 la sola coordinata disponibile è il biennale.
5. **Rimbalzo fra denaro e lettera.** La revisione iniziale e il rendimento successivo condividono il prezzo del quinto minuto. Il contenuto direzionale è ripetuto lasciando un minuto di distanza.
6. **Verbali e Beige Book.** I due gruppi usano le pubblicazioni delle 14:00 dal 13 marzo 2013, quando i controlli hanno la stessa ora. I verbali del 10 aprile 2013 uscirono alle 9:00 e restano fuori dai due gruppi e dai controlli.
7. **Simulazione della verifica di risoluzione.** La componente d'annuncio è una miscela fra zero e una legge di Laplace, adattata ai quantili della revisione iniziale negli annunci. La risposta simulata dipende dalla componente d'annuncio. I prezzi sono arrotondati al tick.

## 14. Cosa era già stato visto

Alla data della conferma erano noti: le pendenze sulla stessa finestra nei tre campioni e il loro confronto con i controlli, del 9 novembre; livello e pendenze a finestre disgiunte sulla Fed, del 27 novembre e di una ripetizione del 24 dicembre con date approssimate dei verbali; le verifiche sui tick della sezione 4. Nessun risultato a finestre disgiunte era stato calcolato sulla BCE.

## 15. Registro delle deviazioni

Il testo delle sezioni 1–14 è quello fissato il 24 dicembre 2026 alle 12:07, prima delle stime. La sua impronta SHA-256, con la sezione 15 vuota, è `3f67c8ee36a22b82fd61746baa06197a533293df857c6432d35376a04337d324`. Le voci seguenti sono dello stesso giorno, dopo la prima esecuzione.

1. **Verosimiglianza esatta.** È prevista dalla sezione 6 ed è stata scritta dopo la prima esecuzione, in `confirmation_analysis/announcement_component.py`. Viene calcolata solo nei campioni che superano la verifica della sezione 8.
2. **Risposta minima rilevabile.** La griglia della simulazione è estesa sotto la risposta di riferimento, per riportare la più piccola risposta rilevabile chiesta dalla sezione 8. Le soglie non cambiano.
3. **Sensibilità aggiunte dopo aver visto i risultati.** Riguardano la dipendenza dalla revisione iniziale: revisione in unità grezze con scala libera, effetti anno, esclusione delle riunioni con le revisioni più grandi, tassi a zero e tassi positivi per la Fed. Solo il confine a dieci minuti era previsto. Servono a cercare di far cadere il risultato, non a sceglierne la versione migliore.
4. **Campione BCE 2000–2012.** Non supera la verifica della sezione 8, quindi la dipendenza dalla revisione iniziale non vi è identificata e non entra nei risultati. La pendenza è stata comunque calcolata una volta durante le prove di robustezza, prima di applicare l'esclusione, e ha lo stesso segno degli altri campioni.
5. **Livello senza lo stato precedente.** Aggiunto dopo aver visto i risultati. Nell'ora prima del comunicato FOMC la variazione è circa un quarto più bassa che nei controlli, e questo può gonfiare il rapporto. La continuazione è quindi stimata anche senza le variabili di quell'ora.
