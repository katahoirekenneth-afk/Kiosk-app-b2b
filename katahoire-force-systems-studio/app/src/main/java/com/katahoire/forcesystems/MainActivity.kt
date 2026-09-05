package com.katahoire.forcesystems

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import java.util.Locale

private val Ink = Color(0xFF08111F)
private val Panel = Color(0xFF102238)
private val Cyan = Color(0xFF22D3EE)
private val Amber = Color(0xFFFFB454)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) = super.onCreate(savedInstanceState) {
        setContent { StudioTheme { StudioApp() } }
    }
}

@Composable private fun StudioTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = darkColorScheme(primary = Cyan, secondary = Amber, background = Ink, surface = Panel), content = content)
}

enum class Tab(val title: String) { SIMULATE("Simulate"), PROJECTS("Projects"), SOURCE("Source"), ASSIST("AI Assist"), MORE("More") }

@Composable fun StudioApp() {
    var tab by remember { mutableStateOf(Tab.SIMULATE) }
    Scaffold(
        topBar = { TopAppBar(title = { Column { Text("Katahoire Force Systems", fontWeight = FontWeight.Bold); Text("Engineering workbench • Stage One", style = MaterialTheme.typography.labelSmall) } }) },
        bottomBar = { NavigationBar { Tab.entries.forEach { item -> NavigationBarItem(selected = tab == item, onClick = { tab = item }, icon = { Icon(when(item){Tab.SIMULATE->Icons.Default.Calculate;Tab.PROJECTS->Icons.Default.Folder;Tab.SOURCE->Icons.Default.ShoppingCart;Tab.ASSIST->Icons.Default.SmartToy;Tab.MORE->Icons.Default.MoreHoriz}, null) }, label = { Text(item.title) }) } } }
    ) { pad -> Box(Modifier.padding(pad).fillMaxSize()) { when(tab) { Tab.SIMULATE -> Simulator(); Tab.PROJECTS -> Projects(); Tab.SOURCE -> SourceParts(); Tab.ASSIST -> AiAssist(); Tab.MORE -> More() } } }
}

@Composable private fun Simulator() {
    var input by remember { mutableStateOf(SimulationInput()) }
    val ledger = remember(input) { SimulationEngine.run(input) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Hybrid force model", style = MaterialTheme.typography.headlineSmall)
        Text("Gravity + pressure + rotation + electrical + thermal. Results are estimates, not fabrication approval.", color = Color.LightGray)
        Card { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            NumberField("Mass", "kg", input.massKg) { input = input.copy(massKg = it) }
            NumberField("Height", "m", input.heightM) { input = input.copy(heightM = it) }
            NumberField("Pressure", "Pa", input.pressurePa) { input = input.copy(pressurePa = it) }
            NumberField("Volume", "m³", input.volumeM3) { input = input.copy(volumeM3 = it) }
            NumberField("Rotor speed", "rpm", input.rpm) { input = input.copy(rpm = it) }
            NumberField("Moment of inertia", "kg·m²", input.inertiaKgM2) { input = input.copy(inertiaKgM2 = it) }
            NumberField("Voltage", "V", input.voltageV) { input = input.copy(voltageV = it) }
            NumberField("Current", "A", input.currentA) { input = input.copy(currentA = it) }
        } }
        ResultCard("Gravity", ledger.gravityJ); ResultCard("Pressure bound", ledger.pressureUpperBoundJ)
        ResultCard("Rotation", ledger.rotationalJ); ResultCard("Electrical input", ledger.electricalInputJ)
        ResultCard("Estimated useful output", ledger.usefulOutputJ)
        ledger.warnings.forEach { AssistChip(onClick = {}, label = { Text(it) }, leadingIcon = { Icon(Icons.Default.Warning, null, tint = Amber) }) }
        Text("STANDARD equations • HYPOTHESIS efficiency = ${(input.assumedEfficiency*100).toInt()}%", style = MaterialTheme.typography.labelMedium, color = Cyan)
    }
}

@Composable private fun NumberField(label:String, unit:String, value:Double, onValue:(Double)->Unit) {
    OutlinedTextField(value = if(value == 0.0) "0" else value.toString(), onValueChange = { it.toDoubleOrNull()?.let(onValue) }, label={Text(label)}, suffix={Text(unit)}, singleLine=true, modifier=Modifier.fillMaxWidth())
}
@Composable private fun ResultCard(label:String, joules:Double) { Card(Modifier.fillMaxWidth()) { Row(Modifier.padding(16.dp).fillMaxWidth(), horizontalArrangement=Arrangement.SpaceBetween) { Text(label); Text(String.format(Locale.US, "%,.1f J", joules), color=Cyan, fontWeight=FontWeight.Bold) } } }

@Composable private fun Projects() = Placeholder("Project evidence", "Versioned inputs, runs, observations, failures, files and tamper-evident hashes. Step 12 Restructure, Step 16 Transition/Development and Step 36 Central Moment Summation/Gain are preserved as USER FRAMEWORK entries.", Icons.Default.Folder)
@Composable private fun SourceParts() = Placeholder("Supplier & RFQ workspace", "Compare local, Alibaba and other suppliers; record quote date, MOQ, lead time, Incoterm and landed-cost assumptions. Export a redacted supplier pack and open Alibaba, WhatsApp or WeChat via user-confirmed share handoffs.", Icons.Default.ShoppingCart)
@Composable private fun AiAssist() = Placeholder("Separated AI assistants", "Gemini, Claude and GPT analyze a signed project snapshot through the backend. They never replace deterministic calculations, disclose chain-of-thought, or receive Android-embedded secrets.", Icons.Default.SmartToy)
@Composable private fun More() = Placeholder("Documents & exchange", "Ingest notes and specifications with citations. Export PDF, CSV/XLSX BOM, SVG/DXF profiles, STEP/IGES references, and STL/3MF/OBJ print meshes. DWG conversion requires a licensed translator.", Icons.Default.Description)

@Composable private fun Placeholder(title:String, body:String, icon: androidx.compose.ui.graphics.vector.ImageVector) { Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement=Arrangement.spacedBy(16.dp)) { Icon(icon,null,Modifier.size(44.dp),tint=Cyan); Text(title,style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.Bold); Text(body,color=Color.LightGray); Button(onClick={}) { Text("Stage One workspace") }; SafetyNotice() } }
@Composable private fun SafetyNotice() { Surface(color=Color(0xFF3B2412),shape=RoundedCornerShape(12.dp)) { Row(Modifier.padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)) { Icon(Icons.Default.HealthAndSafety,null,tint=Amber); Text("Do not fabricate pressure, high-voltage, thermal or high-speed rotating equipment from app output without qualified engineering review and applicable certification.",style=MaterialTheme.typography.bodySmall) } } }

