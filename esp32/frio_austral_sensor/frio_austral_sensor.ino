/*
 * Frío-Austral Track — Sensor de temperatura y humedad para la cámara de frío.
 *
 * Placa:     ESP32 (cualquier modelo con Bluetooth, por ejemplo ESP32 DevKit V1)
 * Sensor:    DHT22 (AM2302) conectado al pin DATA_PIN
 * Librería:  "DHT sensor library" de Adafruit (instalar desde el Gestor de librerías,
 *            acepta también instalar "Adafruit Unified Sensor").
 *            El Bluetooth usa la librería BLE que ya viene con el paquete de placas ESP32.
 *
 * Funcionamiento:
 *  1. Cada 5 minutos mide la temperatura y la humedad.
 *  2. Si hay un teléfono conectado (app web Frío-Austral Track), le envía la lectura
 *     por Bluetooth de baja energía (BLE) como una notificación con este JSON:
 *        {"t": -19.5, "h": 62.1, "edad_s": 0}
 *  3. Si no hay teléfono conectado, guarda la lectura en su memoria. Cuando el teléfono
 *     se vuelve a conectar, le envía las lecturas guardadas en orden, cada una con
 *     "edad_s" = segundos transcurridos desde que se midió, para que la app calcule
 *     la fecha y hora real de la medición.
 *
 * Conexión del DHT22:  VCC -> 3V3 · GND -> GND · DATA -> GPIO 4 (con resistencia de 10 kΩ a 3V3
 * si el módulo no la trae).
 */
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include <DHT.h>

// ------------------------------------------------------------------ configuración
#define NOMBRE_BLE       "FrioAustral-ESP32"     // la app busca dispositivos que empiecen con "FrioAustral"
#define DATA_PIN         4
#define TIPO_DHT         DHT22
#define INTERVALO_MS     (5UL * 60UL * 1000UL)    // 5 minutos (el backend exige 5 min entre lecturas)
#define MAX_GUARDADAS    288                      // 24 horas de lecturas cada 5 minutos

// Deben coincidir con frontend/src/utils/sensorBle.js
#define SERVICIO_UUID    "8f1c0001-5a3e-4b7a-9e2d-46a0f1a7c0de"
#define LECTURA_UUID     "8f1c0002-5a3e-4b7a-9e2d-46a0f1a7c0de"

// ------------------------------------------------------------------ estado
struct Lectura {
  float temperatura;
  float humedad;
  unsigned long medidaEnMs;   // millis() al momento de medir
};

Lectura guardadas[MAX_GUARDADAS];
int cantidadGuardadas = 0;

DHT dht(DATA_PIN, TIPO_DHT);
BLECharacteristic *caracteristica = nullptr;
volatile bool telefonoConectado = false;
unsigned long conectadoDesdeMs = 0;
unsigned long ultimaMedicionMs = 0;
bool primeraMedicion = true;

// ------------------------------------------------------------------ BLE
class EventosServidor : public BLEServerCallbacks {
  void onConnect(BLEServer *servidor) override {
    telefonoConectado = true;
    conectadoDesdeMs = millis();
    Serial.println("Teléfono conectado");
  }
  void onDisconnect(BLEServer *servidor) override {
    telefonoConectado = false;
    Serial.println("Teléfono desconectado. Las lecturas se guardarán en el ESP32.");
    BLEDevice::startAdvertising();   // vuelve a quedar visible para reconectarse
  }
};

void enviarPorBle(const Lectura &l) {
  unsigned long edadSeg = (millis() - l.medidaEnMs) / 1000UL;
  char json[64];
  snprintf(json, sizeof(json), "{\"t\":%.2f,\"h\":%.2f,\"edad_s\":%lu}", l.temperatura, l.humedad, edadSeg);
  caracteristica->setValue((uint8_t *)json, strlen(json));
  caracteristica->notify();
  Serial.print("Enviada: ");
  Serial.println(json);
}

// ------------------------------------------------------------------ memoria del ESP32
void guardarLectura(const Lectura &l) {
  if (cantidadGuardadas == MAX_GUARDADAS) {
    // Memoria llena: se descarta la lectura más antigua.
    for (int i = 1; i < MAX_GUARDADAS; i++) guardadas[i - 1] = guardadas[i];
    cantidadGuardadas--;
  }
  guardadas[cantidadGuardadas++] = l;
  Serial.printf("Guardada en el ESP32 (%d pendientes)\n", cantidadGuardadas);
}

void enviarGuardadas() {
  // Se espera 2 segundos después de conectar para que la app alcance a suscribirse.
  if (cantidadGuardadas == 0 || millis() - conectadoDesdeMs < 2000) return;
  Serial.printf("Enviando %d lecturas guardadas\n", cantidadGuardadas);
  for (int i = 0; i < cantidadGuardadas && telefonoConectado; i++) {
    enviarPorBle(guardadas[i]);
    delay(150);
  }
  if (telefonoConectado) cantidadGuardadas = 0;
}

// ------------------------------------------------------------------ programa
void setup() {
  Serial.begin(115200);
  dht.begin();

  BLEDevice::init(NOMBRE_BLE);
  BLEServer *servidor = BLEDevice::createServer();
  servidor->setCallbacks(new EventosServidor());
  BLEService *servicio = servidor->createService(SERVICIO_UUID);
  caracteristica = servicio->createCharacteristic(LECTURA_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  caracteristica->addDescriptor(new BLE2902());
  servicio->start();

  BLEAdvertising *anuncio = BLEDevice::getAdvertising();
  anuncio->addServiceUUID(SERVICIO_UUID);
  anuncio->setScanResponse(true);
  BLEDevice::startAdvertising();
  Serial.println("Sensor Frío-Austral listo. Esperando conexión del teléfono…");
}

void loop() {
  if (telefonoConectado) enviarGuardadas();

  if (primeraMedicion || millis() - ultimaMedicionMs >= INTERVALO_MS) {
    primeraMedicion = false;
    ultimaMedicionMs = millis();

    Lectura l;
    l.temperatura = dht.readTemperature();
    l.humedad = dht.readHumidity();
    l.medidaEnMs = millis();

    if (isnan(l.temperatura) || isnan(l.humedad)) {
      Serial.println("No se pudo leer el DHT22. Revise la conexión.");
    } else if (telefonoConectado && cantidadGuardadas == 0) {
      enviarPorBle(l);
    } else {
      guardarLectura(l);
    }
  }
  delay(200);
}
