// Simcenter STAR-CCM+ Java Macro: Step 03 - Physics Continuum & Developed Inlet BCs
// Matches OpenFOAM 14: Water 20 C (rho=998.2 kg/m3, nu=1.004e-6 m2/s -> mu=1.0021928e-3 Pa-s)
// Steady RANS k-omega SST, All-y+ wall treatment, 2nd-order upwind, precursor inlet profile
// Usage: starccm+ -batch Step03_PhysicsAndBCs.java pipeBend_02_poly_mesh.sim
package macro;

import java.io.File;
import java.util.Locale;

import star.common.*;
import star.base.neo.*;
import star.metrics.*;
import star.flow.*;
import star.material.*;
import star.turbulence.*;
import star.kwturb.*;
import star.segregatedflow.*;

public class Step03_PhysicsAndBCs extends StarMacro {

    private static final String DEFAULT_WORK_DIR = "C:\\Users\\Admin\\Desktop\\90-pipe-star";

    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        File workDir = resolveWorkDir(sim);

        // 1. Create steady incompressible k-omega SST physics continuum (idempotent if re-run)
        if (sim.getContinuumManager().has("Water_SST_Re50k")) {
            sim.getContinuumManager().remove(sim.getContinuumManager().getObject("Water_SST_Re50k"));
        }
        PhysicsContinuum phys = sim.getContinuumManager().createContinuum(PhysicsContinuum.class);
        phys.setPresentationName("Water_SST_Re50k");

        phys.enable(ThreeDimensionalModel.class);
        phys.enable(SteadyModel.class);
        phys.enable(SingleComponentLiquidModel.class);
        phys.enable(SegregatedFlowModel.class);
        phys.enable(ConstantDensityModel.class);
        phys.enable(TurbulentModel.class);
        phys.enable(RansTurbulenceModel.class);
        phys.enable(KOmegaTurbulence.class);
        phys.enable(SstKwTurbModel.class);
        phys.enable(KwAllYplusWallTreatment.class);

        // 2. Water properties at 20 C (exact match to OpenFOAM nu = 1.004e-6 m2/s, rho = 998.2 kg/m3)
        SingleComponentLiquidModel liquidModel = phys.getModelManager().getModel(SingleComponentLiquidModel.class);
        Liquid water = (Liquid) liquidModel.getMaterial();
        ConstantMaterialPropertyMethod rhoProp = (ConstantMaterialPropertyMethod)
            water.getMaterialProperties().getMaterialProperty(ConstantDensityProperty.class).getMethod();
        rhoProp.getQuantity().setValue(998.2);

        ConstantMaterialPropertyMethod muProp = (ConstantMaterialPropertyMethod)
            water.getMaterialProperties().getMaterialProperty(DynamicViscosityProperty.class).getMethod();
        muProp.getQuantity().setValue(1.0021928e-3); // 998.2 * 1.004e-6 Pa-s

        // Second-order convection discretization
        SegregatedFlowModel segFlow = phys.getModelManager().getModel(SegregatedFlowModel.class);
        segFlow.getUpwindOption().setSelected(FlowUpwindOption.Type.SECOND_ORDER);

        SstKwTurbModel sstModel = phys.getModelManager().getModel(SstKwTurbModel.class);
        sstModel.getUpwindOption().setSelected(UpwindOption.Type.SECOND_ORDER);

        // Assign continuum to Fluid region
        Region fluidRegion = sim.getRegionManager().getRegion("Fluid");
        phys.add(fluidRegion);

        // 3. Initial conditions (zero initial internal velocity avoids iter-1 bend wall shock)
        VelocityProfile initVel = phys.getInitialConditions().get(VelocityProfile.class);
        initVel.getMethod(ConstantVectorProfileMethod.class).getQuantity().setComponents(0.0, 0.0, 0.0);

        TurbulenceIntensityProfile initTi = phys.getInitialConditions().get(TurbulenceIntensityProfile.class);
        initTi.getMethod(ConstantScalarProfileMethod.class).getQuantity().setValue(0.0414);

        TurbulentViscosityRatioProfile initTvr = phys.getInitialConditions().get(TurbulentViscosityRatioProfile.class);
        initTvr.getMethod(ConstantScalarProfileMethod.class).getQuantity().setValue(10.0);

        // 4. Import precursor fully-developed radial profile CSV (r, Ux, k, omega)
        File csvFile = new File(workDir, "inlet_profile_starccm.csv");
        if (!csvFile.exists()) {
            throw new RuntimeException("Missing inlet profile CSV: " + csvFile.getAbsolutePath());
        }
        if (sim.getTableManager().has("inlet_profile_starccm")) {
            sim.getTableManager().remove(sim.getTableManager().getObject("inlet_profile_starccm"));
        }
        FileTable profileTable = (FileTable) sim.getTableManager().createFromFile(csvFile.getAbsolutePath());
        profileTable.setPresentationName("inlet_profile_starccm");

        // Create UserFieldFunctions interpolating (Ux, k, omega) from radial coordinate r = sqrt(y^2 + z^2)
        UserFieldFunction rInlet = createOrReplaceFieldFunction(
            sim, "r_inlet", "Inlet Radial Distance",
            "sqrt(pow($$Position[1], 2) + pow($$Position[2], 2))"
        );
        UserFieldFunction uxInlet = createOrReplaceFieldFunction(
            sim, "Ux_inlet", "Developed Inlet Axial Velocity",
            "interpolateTable(@Table(\"inlet_profile_starccm\"), \"r\", LINEAR, \"Ux\", ${r_inlet})"
        );
        UserFieldFunction kInlet = createOrReplaceFieldFunction(
            sim, "k_inlet", "Developed Inlet TKE",
            "interpolateTable(@Table(\"inlet_profile_starccm\"), \"r\", LINEAR, \"k\", ${r_inlet})"
        );
        UserFieldFunction omegaInlet = createOrReplaceFieldFunction(
            sim, "omega_inlet", "Developed Inlet Omega",
            "interpolateTable(@Table(\"inlet_profile_starccm\"), \"r\", LINEAR, \"omega\", ${r_inlet})"
        );

        // 5. Apply boundary conditions on inlet, outlet, walls
        Boundary inlet = fluidRegion.getBoundaryManager().getBoundary("inlet");
        inlet.getConditions().get(InletVelocityOption.class).setSelected(InletVelocityOption.Type.MAGNITUDE_DIRECTION);
        inlet.getConditions().get(FlowDirectionOption.class).setSelected(FlowDirectionOption.Type.COMPONENTS);
        inlet.getValues().get(FlowDirectionProfile.class).getMethod(ConstantVectorProfileMethod.class)
            .getQuantity().setComponents(1.0, 0.0, 0.0);
        inlet.getValues().get(VelocityMagnitudeProfile.class)
            .setMethod(FunctionScalarProfileMethod.class);
        inlet.getValues().get(VelocityMagnitudeProfile.class)
            .getMethod(FunctionScalarProfileMethod.class).setFieldFunction(uxInlet);

        inlet.getConditions().get(KwTurbSpecOption.class).setSelected(KwTurbSpecOption.Type.K_OMEGA);
        inlet.getValues().get(TurbulentKineticEnergyProfile.class).setMethod(FunctionScalarProfileMethod.class);
        inlet.getValues().get(TurbulentKineticEnergyProfile.class)
            .getMethod(FunctionScalarProfileMethod.class).setFieldFunction(kInlet);
        inlet.getValues().get(SpecificDissipationRateProfile.class).setMethod(FunctionScalarProfileMethod.class);
        inlet.getValues().get(SpecificDissipationRateProfile.class)
            .getMethod(FunctionScalarProfileMethod.class).setFieldFunction(omegaInlet);

        Boundary outlet = fluidRegion.getBoundaryManager().getBoundary("outlet");
        outlet.getValues().get(StaticPressureProfile.class)
            .getMethod(ConstantScalarProfileMethod.class).getQuantity().setValue(0.0);

        Boundary walls = fluidRegion.getBoundaryManager().getBoundary("walls");
        walls.getConditions().get(WallShearStressOption.class).setSelected(WallShearStressOption.Type.NO_SLIP);
        walls.getConditions().get(WallSurfaceOption.class).setSelected(WallSurfaceOption.Type.SMOOTH);

        // Avoid compiler warning for unused local reference
        if (rInlet == null) {
            throw new RuntimeException("Failed to create r_inlet field function.");
        }

        File outSim = new File(workDir, "pipeBend_03_setup.sim");
        sim.saveState(outSim.getAbsolutePath());
        sim.println(String.format(Locale.US, "Step03_PhysicsAndBCs complete -> %s", outSim.getAbsolutePath()));
    }

    private UserFieldFunction createOrReplaceFieldFunction(Simulation sim, String name, String displayName, String expr) {
        FieldFunctionManager ffm = sim.getFieldFunctionManager();
        if (ffm.has(name)) {
            ffm.remove(ffm.getObject(name));
        }
        if (ffm.has(displayName)) {
            ffm.remove(ffm.getObject(displayName));
        }
        UserFieldFunction ff = ffm.createFieldFunction();
        ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
        ff.setPresentationName(displayName);
        ff.setFunctionName(name);
        ff.setDefinition(expr);
        return ff;
    }

    private File resolveWorkDir(Simulation sim) {
        File winDir = new File(DEFAULT_WORK_DIR);
        if (winDir.exists()) return winDir;
        String sdir = sim.getSessionDir();
        if (sdir != null && !sdir.isEmpty()) {
            File f = new File(sdir);
            if (f.exists()) return f;
        }
        return new File(".").getAbsoluteFile();
    }
}
