package com.katahoire.forcesystems

import kotlin.math.PI
import kotlin.math.max

enum class Provenance { USER_FRAMEWORK, STANDARD, ASSISTANT_DERIVED_PROPOSAL, HYPOTHESIS, OBSERVED, FAILED_REJECTED }

data class SimulationInput(
    val massKg: Double = 20.0,
    val heightM: Double = 5.0,
    val pressurePa: Double = 600_000.0,
    val volumeM3: Double = 0.02,
    val rpm: Double = 1_500.0,
    val inertiaKgM2: Double = 0.08,
    val voltageV: Double = 230.0,
    val currentA: Double = 10.0,
    val durationS: Double = 60.0,
    val thermalMassKg: Double = 15.0,
    val specificHeatJkgK: Double = 500.0,
    val deltaTemperatureK: Double = 80.0,
    val assumedEfficiency: Double = 0.75,
)

data class EnergyLedger(
    val gravityJ: Double,
    val pressureUpperBoundJ: Double,
    val rotationalJ: Double,
    val electricalInputJ: Double,
    val sensibleHeatJ: Double,
    val usefulOutputJ: Double,
    val lossesJ: Double,
    val warnings: List<String>,
)

object SimulationEngine {
    fun run(i: SimulationInput): EnergyLedger {
        require(i.massKg >= 0 && i.heightM >= 0 && i.pressurePa >= 0 && i.volumeM3 >= 0)
        require(i.rpm >= 0 && i.inertiaKgM2 >= 0 && i.voltageV >= 0 && i.currentA >= 0 && i.durationS >= 0)
        require(i.thermalMassKg >= 0 && i.specificHeatJkgK >= 0 && i.deltaTemperatureK >= 0)
        require(i.assumedEfficiency in 0.0..1.0)
        val gravity = i.massKg * 9.80665 * i.heightM
        // STANDARD conservative screening bound only; a real gas requires an EOS and boundary conditions.
        val pressure = i.pressurePa * i.volumeM3
        val omega = i.rpm * 2.0 * PI / 60.0
        val rotational = 0.5 * i.inertiaKgM2 * omega * omega
        val electrical = i.voltageV * i.currentA * i.durationS
        val heat = i.thermalMassKg * i.specificHeatJkgK * i.deltaTemperatureK
        val available = gravity + pressure + rotational + electrical
        val useful = available * i.assumedEfficiency
        val warnings = buildList {
            if (heat > useful) add("Requested sensible heat exceeds estimated useful energy.")
            if (i.pressurePa > 1_000_000) add("Pressure exceeds Stage One desk-study limit; require qualified pressure-vessel review.")
            if (i.rpm > 3_000) add("Rotor speed exceeds Stage One desk-study limit; require containment and rotor-dynamics review.")
        }
        return EnergyLedger(gravity, pressure, rotational, electrical, heat, useful, max(0.0, available - useful), warnings)
    }
}

