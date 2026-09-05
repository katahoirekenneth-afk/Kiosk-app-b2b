package com.katahoire.forcesystems

import org.junit.Assert.assertEquals
import org.junit.Test

class SimulationEngineTest {
    @Test fun energyLedgerUsesConservativeEquations() {
        val result = SimulationEngine.run(SimulationInput(massKg=10.0,heightM=2.0,pressurePa=100.0,volumeM3=2.0,rpm=0.0,inertiaKgM2=0.0,voltageV=10.0,currentA=2.0,durationS=3.0,thermalMassKg=0.0,assumedEfficiency=0.5))
        assertEquals(196.133, result.gravityJ, 0.001)
        assertEquals(200.0, result.pressureUpperBoundJ, 0.001)
        assertEquals(60.0, result.electricalInputJ, 0.001)
        assertEquals(228.0665, result.usefulOutputJ, 0.001)
    }
}

