// The US rule (biggest metro first) hides Turin behind Milan and most provincial capitals behind their suburbs.
// Italians read a map by capoluoghi, so those are placed first: the weight multiplies the population used for
// the order and for the zoom floor; the population printed on the plate stays the real one.
const REGIONE = ["Torino", "Aosta", "Milano", "Trento", "Venezia", "Trieste", "Genova", "Bologna", "Firenze", "Perugia",
  "Ancona", "Roma", "L'Aquila", "Campobasso", "Napoli", "Bari", "Potenza", "Catanzaro", "Palermo", "Cagliari"];
const PROVINCIA = ["Alessandria", "Asti", "Biella", "Cuneo", "Novara", "Verbania", "Vercelli", "Bergamo", "Brescia", "Como",
  "Cremona", "Lecco", "Lodi", "Mantova", "Monza", "Pavia", "Sondrio", "Varese", "Bolzano", "Belluno", "Padova", "Rovigo",
  "Treviso", "Verona", "Vicenza", "Gorizia", "Pordenone", "Udine", "Imperia", "La Spezia", "Savona", "Ferrara", "Forlì",
  "Cesena", "Modena", "Parma", "Piacenza", "Ravenna", "Reggio nell'Emilia", "Rimini", "Arezzo", "Grosseto", "Livorno",
  "Lucca", "Massa", "Carrara", "Pisa", "Pistoia", "Prato", "Siena", "Terni", "Ascoli Piceno", "Fermo", "Macerata", "Pesaro",
  "Urbino", "Frosinone", "Latina", "Rieti", "Viterbo", "Chieti", "Pescara", "Teramo", "Isernia", "Avellino", "Benevento",
  "Caserta", "Salerno", "Andria", "Barletta", "Trani", "Brindisi", "Foggia", "Lecce", "Taranto", "Matera", "Cosenza",
  "Crotone", "Reggio di Calabria", "Vibo Valentia", "Agrigento", "Caltanissetta", "Catania", "Enna", "Messina", "Ragusa",
  "Siracusa", "Trapani", "Nuoro", "Oristano", "Sassari", "Carbonia", "Iglesias", "Olbia", "Tempio Pausania", "Lanusei",
  "Tortolì", "Sanluri", "Villacidro"];
const W_REGIONE = 12, W_PROVINCIA = 3;
const weight = new Map([...PROVINCIA.map((n) => [n, W_PROVINCIA]), ...REGIONE.map((n) => [n, W_REGIONE])]);

export const CAPOLUOGHI = { REGIONE, PROVINCIA };
export const placeWeight = (city) => (city.population || 0) * (weight.get(city.name) || 1);
export const isCapoluogo = (city) => weight.has(city.name);
export const isCapoluogoRegione = (city) => weight.get(city.name) === W_REGIONE;

const cache = new WeakMap();
/** The cities in placing order (capoluoghi weighted up), cached per cities array. */
export function placeOrder(cities) {
  let o = cache.get(cities);
  if (!o) {
    // Regional capitals go first whatever their size: Aosta would otherwise lose its spot to Bergamo's plate.
    o = [...cities].sort((a, b) => isCapoluogoRegione(b) - isCapoluogoRegione(a) || placeWeight(b) - placeWeight(a));
    cache.set(cities, o);
  }
  return o;
}
