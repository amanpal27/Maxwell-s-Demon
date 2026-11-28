#include <Arduino.h>

const byte RELAY_PIN = 7;
const byte COMP_PIN = 2;
const byte CAP_PIN = A0;

const unsigned long GAP_MIN_MS = 1500;   // random wait between clicks,
const unsigned long GAP_MAX_MS = 4500;   // uniform in [MIN, MAX] (mean 3 s)
unsigned long cyclePeriod = 3000;        // re-drawn after every click
const unsigned long RELAY_PULSE = 20;

const float ADC_REFERENCE = 5.0;
const float DIVIDER_FACTOR = 2.0;

enum Phase { IDLE, PHASE_3, PHASE_5, PHASE_7 };

Phase activePhase = IDLE;

const char* phase3Runs[] = {"C1uF", "C10uF", "C100uF"};
const char* phase5Runs[] = {"R01", "R02", "R03", "R04",
                            "R05", "R06", "R07", "R08"};
const char* phase7Runs[] = {"T0", "T27", "T50"};

const byte phase3Count = 3;
const byte phase5Count = 8;
const byte phase7Count = 3;

const unsigned int phase3Cycles = 40;
const unsigned int phase5Cycles = 300;
const unsigned int phase7Cycles = 400;

byte runIndex = 0;
unsigned int cycleCount = 0;

unsigned long cycleStart = 0;
unsigned long relayStart = 0;
unsigned long eventTime = 0;
unsigned long transitions = 0;

bool relayActive = false;
bool experimentRunning = false;
bool awaitingNext = false;
bool lastComparatorState = LOW;

const char* getPhaseName() {
  switch (activePhase) {
    case PHASE_3: return "PHASE3";
    case PHASE_5: return "PHASE5";
    case PHASE_7: return "PHASE7";
    default: return "IDLE";
  }
}

const char* getRunName() {
  if (activePhase == PHASE_3) return phase3Runs[runIndex];
  if (activePhase == PHASE_5) return phase5Runs[runIndex];
  if (activePhase == PHASE_7) return phase7Runs[runIndex];
  return "NONE";
}

unsigned int getCycleLimit() {
  if (activePhase == PHASE_3) return phase3Cycles;
  if (activePhase == PHASE_5) return phase5Cycles;
  if (activePhase == PHASE_7) return phase7Cycles;
  return 0;
}

byte getRunLimit() {
  if (activePhase == PHASE_3) return phase3Count;
  if (activePhase == PHASE_5) return phase5Count;
  if (activePhase == PHASE_7) return phase7Count;
  return 0;
}

void activateRelay() {
  digitalWrite(RELAY_PIN, HIGH);
  relayActive = true;
}

void deactivateRelay() {
  digitalWrite(RELAY_PIN, LOW);
  relayActive = false;
}

void printCSVRecord() {
  int raw = analogRead(CAP_PIN);
  float capacitorVoltage =
      (raw * ADC_REFERENCE / 1023.0) * DIVIDER_FACTOR;

  int comparator = digitalRead(COMP_PIN);

  Serial.print("DATA,");
  Serial.print(getPhaseName());
  Serial.print(",");
  Serial.print(getRunName());
  Serial.print(",");
  Serial.print(cycleCount);
  Serial.print(",");
  Serial.print(eventTime);
  Serial.print(",");
  Serial.print(RELAY_PULSE);
  Serial.print(",");
  Serial.print(comparator);
  Serial.print(",");
  Serial.print(transitions);
  Serial.print(",");
  Serial.println(capacitorVoltage, 3);
}

void startExperiment(Phase selectedPhase) {
  deactivateRelay();

  activePhase = selectedPhase;
  runIndex = 0;
  cycleCount = 0;

  experimentRunning = true;
  awaitingNext = false;

  cycleStart = millis();
  cyclePeriod = random(GAP_MIN_MS, GAP_MAX_MS + 1);
  lastComparatorState = digitalRead(COMP_PIN);

  Serial.print("START,");
  Serial.print(getPhaseName());
  Serial.print(",");
  Serial.println(getRunName());
}

void stopExperiment() {
  deactivateRelay();

  experimentRunning = false;
  awaitingNext = false;
  activePhase = IDLE;

  Serial.println("STOPPED");
}

void advanceRun() {
  awaitingNext = true;
  experimentRunning = false;

  Serial.print("RUN_COMPLETE,");
  Serial.println(getRunName());
  Serial.println("Change the physical setup if required, then send NEXT");
}

void nextRun() {
  if (!awaitingNext) {
    Serial.println("NO RUN WAITING");
    return;
  }

  runIndex++;

  if (runIndex >= getRunLimit()) {
    Serial.println("PHASE_COMPLETE");
    activePhase = IDLE;
    awaitingNext = false;
    return;
  }

  cycleCount = 0;
  transitions = 0;
  awaitingNext = false;
  experimentRunning = true;
  cycleStart = millis();
  cyclePeriod = random(GAP_MIN_MS, GAP_MAX_MS + 1);
  lastComparatorState = digitalRead(COMP_PIN);

  Serial.print("NEXT_RUN,");
  Serial.println(getRunName());
}

void updateComparator() {
  bool currentState = digitalRead(COMP_PIN);

  if (currentState != lastComparatorState) {
    transitions++;
    lastComparatorState = currentState;
  }
}

void executeCycle() {
  if (!experimentRunning) return;

  unsigned long now = millis();

  if (!relayActive && now - cycleStart >= cyclePeriod) {
    cycleStart = now;
    relayStart = now;
    eventTime = now;
    transitions = 0;
    cycleCount++;

    activateRelay();
    cyclePeriod = random(GAP_MIN_MS, GAP_MAX_MS + 1);
  }

  if (relayActive && now - relayStart >= RELAY_PULSE) {
    deactivateRelay();
    printCSVRecord();

    if (cycleCount >= getCycleLimit()) {
      advanceRun();
    }
  }
}

void processCommands() {
  if (!Serial.available()) return;

  String command = Serial.readStringUntil('\n');
  command.trim();
  command.toUpperCase();

  if (command == "P3") {
    if (!experimentRunning && !awaitingNext)
      startExperiment(PHASE_3);
    else
      Serial.println("BUSY");
  }
  else if (command == "P5") {
    if (!experimentRunning && !awaitingNext)
      startExperiment(PHASE_5);
    else
      Serial.println("BUSY");
  }
  else if (command == "P7") {
    if (!experimentRunning && !awaitingNext)
      startExperiment(PHASE_7);
    else
      Serial.println("BUSY");
  }
  else if (command == "NEXT") {
    nextRun();
  }
  else if (command == "STOP") {
    stopExperiment();
  }
  else {
    Serial.println("INVALID COMMAND");
  }
}

void setup() {
  pinMode(RELAY_PIN, OUTPUT);
  pinMode(COMP_PIN, INPUT);

  deactivateRelay();

  Serial.begin(9600);
  randomSeed(analogRead(A5) ^ micros());  // A5 left unconnected
  Serial.setTimeout(50);

  lastComparatorState = digitalRead(COMP_PIN);

  Serial.println("RELAY CONTROLLER READY");
  Serial.println("COMMANDS: P3, P5, P7, NEXT, STOP");
  Serial.println(
    "DATA,phase,run,cycle,time_ms,relay_on_ms,comparator,transitions,capacitor_v"
  );
}

void loop() {
  updateComparator();
  processCommands();
  executeCycle();
}
