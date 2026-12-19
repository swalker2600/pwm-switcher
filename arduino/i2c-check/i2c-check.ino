// OLED / I2C check for the PWM switcher (D1 mini, SDA GPIO0, SCL GPIO2).
// Every 2 s it prints the idle level of both lines, then scans the bus.
// A working SH1106 shows up at 0x3C (some modules use 0x3D).
// The MOSFET gate pins are driven low first, so the outputs stay off.

#include <Wire.h>

const uint8_t PIN_SDA = 4;
const uint8_t PIN_SCL = 5;
const uint8_t GATES[] = { 4, 5, 12, 13, 14 };

void setup() {
    for( uint8_t p : GATES ) {
        pinMode( p, OUTPUT );
        digitalWrite( p, LOW );
    }
    Serial.begin( 115200 );
    delay( 200 );
    Serial.println();
    Serial.println( F( "I2C check: SDA GPIO0, SCL GPIO2" ) );
}

void loop() {
    // Lines released (inputs): the OLED's pull-ups should hold both high
    pinMode( PIN_SDA, INPUT );
    pinMode( PIN_SCL, INPUT );
    delay( 5 );
    int sda = digitalRead( PIN_SDA ), scl = digitalRead( PIN_SCL );
    Serial.printf( "idle: SDA=%s SCL=%s\n", sda ? "high" : "LOW", scl ? "high" : "LOW" );
    if( !sda )
        Serial.println( F( "  SDA held low: shorted, OLED holding it, or USB serial adapter pulling GPIO0 low" ) );
    if( !scl )
        Serial.println( F( "  SCL held low: short to GND or wiring error" ) );

    Wire.begin( PIN_SDA, PIN_SCL );
    Wire.setClock( 100000 );
    uint8_t found = 0;
    for( uint8_t a = 1; a < 127; a++ ) {
        Wire.beginTransmission( a );
        uint8_t err = Wire.endTransmission();
        if( err == 0 ) {
            Serial.printf( "  found device at 0x%02X\n", a );
            found++;
        }
    }
    if( !found )
        Serial.println( F( "  no I2C devices found" ) );
    delay( 2000 );
}
