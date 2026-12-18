// Simcenter STAR-CCM+ Java Macro: Step 05 - Automated Visuals & CSV Line Probe Export
// Exports 1920x1080 PNGs matching OpenFOAM camera views & scales + theta=90 centerline CSV
// Usage: starccm+ -batch Step05_PostProcess.java pipeBend_04_solved.sim
package macro;

import java.io.File;
import java.util.Locale;

import star.common.*;
import star.base.neo.*;
import star.vis.*;

public class Step05_PostProcess extends StarMacro {

    private static final String DEFAULT_WORK_DIR = "C:\\Users\\Admin\\Desktop\\90-pipe-star";

    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        File workDir = resolveWorkDir(sim);
        Units meters = (Units) sim.getUnitsManager().getObject("m");

        Region fluid = sim.getRegionManager().getRegion("Fluid");
        Part midplane = sim.getPartManager().getObject("midplane_z0");
        Part theta45 = sim.getPartManager().getObject("theta45");
        Part theta90 = sim.getPartManager().getObject("theta90");
        Part out1D = sim.getPartManager().getObject("out1D");

        FieldFunction velMag = sim.getFieldFunctionManager().getFunction("Velocity").getMagnitudeFunction();
        FieldFunction velY = sim.getFieldFunctionManager().getFunction("Velocity").getComponentFunction(1);
        FieldFunction velVec = sim.getFieldFunctionManager().getFunction("Velocity");

        // 1. Midplane (z=0) Velocity Magnitude Contour Scene (0.0 - 1.35 m/s, matches OpenFOAM scale)
        Scene midScene = sim.getSceneManager().createScene("Scene_Centerline_Velocity");
        ScalarDisplayer midDisp = midScene.getDisplayerManager().createScalarDisplayer("Scalar 1");
        midDisp.getInputParts().setObjects(midplane);
        midDisp.getScalarDisplayQuantity().setFieldFunction(velMag);
        midDisp.getScalarDisplayQuantity().setRange(new DoubleVector(new double[]{0.0, 1.35}));
        midDisp.setFillMode(ScalarFillMode.NODE_SMOOTH);

        CurrentView midView = midScene.getCurrentView();
        midView.setInput(
            new DoubleVector(new double[]{0.175, 0.275, 0.0}),
            new DoubleVector(new double[]{0.175, 0.275, 1.1}),
            new DoubleVector(new double[]{0.0, 1.0, 0.0}),
            0.35, 1, 30.0
        );
        midScene.printAndWait(new File(workDir, "starccm_centerline_velocity.png").getAbsolutePath(), 1, 1920, 1080, true, false);

        // 2. Mesh Cross-Section Scene at theta=45 deg
        Scene meshScene = sim.getSceneManager().createScene("Scene_Mesh_Theta45");
        PartDisplayer meshDisp = meshScene.getDisplayerManager().createPartDisplayer("Mesh 1");
        meshDisp.getInputParts().setObjects(theta45);
        meshDisp.setMesh(true);
        meshDisp.setSurface(true);

        CurrentView meshView = meshScene.getCurrentView();
        meshView.setInput(
            new DoubleVector(new double[]{0.303033, 0.021967, 0.0}),
            new DoubleVector(new double[]{0.303033 + 0.1414, 0.021967 + 0.1414, 0.0}),
            new DoubleVector(new double[]{0.0, 0.0, 1.0}),
            0.032, 1, 30.0
        );
        meshScene.printAndWait(new File(workDir, "starccm_mesh_theta45.png").getAbsolutePath(), 1, 1920, 1080, true, false);

        // 3. Dean Vortex Cross-Section Scenes at theta=90 and 1D downstream
        exportDeanScene(sim, theta90, velY, velVec, "Scene_Dean_Theta90",
            new double[]{0.325, 0.075, 0.0}, new double[]{0.325, 0.275, 0.0},
            new File(workDir, "starccm_dean_theta90.png").getAbsolutePath());

        exportDeanScene(sim, out1D, velY, velVec, "Scene_Dean_Out1D",
            new double[]{0.325, 0.125, 0.0}, new double[]{0.325, 0.325, 0.0},
            new File(workDir, "starccm_dean_out1D.png").getAbsolutePath());

        // 4. Export Residuals plot PNG
        if (sim.getPlotManager().has("Residuals")) {
            StarPlot resPlot = sim.getPlotManager().getObject("Residuals");
            resPlot.encode(new File(workDir, "starccm_residuals.png").getAbsolutePath(), "png", 1920, 1080);
        }

        // 5. Export Line Probe at theta=90 deg (x = 0.300 -> 0.350 m, y = 0.075 m, z = 0) for OpenFOAM overlay
        LinePart line90 = sim.getPartManager().createLinePart(
            new NeoObjectVector(new Object[]{fluid}),
            new DoubleVector(new double[]{0.300, 0.075, 0.0}),
            new DoubleVector(new double[]{0.350, 0.075, 0.0}),
            200
        );
        line90.setPresentationName("theta90_centerline_probe");

        XyzInternalTable probeTable = sim.getTableManager().createTable(XyzInternalTable.class);
        probeTable.setPresentationName("theta90_centerline_starccm");
        probeTable.getParts().setObjects(line90);
        probeTable.setFieldFunctions(new NeoObjectVector(new Object[]{
            velVec.getComponentFunction(0),
            velVec.getComponentFunction(1),
            velVec.getComponentFunction(2),
            sim.getFieldFunctionManager().getFunction("StaticPressure")
        }));
        probeTable.extract();
        probeTable.export(new File(workDir, "theta90_centerline_starccm.csv").getAbsolutePath(), ",");

        sim.println(String.format(Locale.US, "Step05_PostProcess complete: PNGs & CSV written to %s", workDir.getAbsolutePath()));
    }

    private void exportDeanScene(Simulation sim, Part section, FieldFunction axialVel, FieldFunction vecVel,
                                 String sceneName, double[] focus, double[] eye, String outPng) {
        Scene sc = sim.getSceneManager().createScene(sceneName);

        ScalarDisplayer sDisp = sc.getDisplayerManager().createScalarDisplayer("Scalar 1");
        sDisp.getInputParts().setObjects(section);
        sDisp.getScalarDisplayQuantity().setFieldFunction(axialVel);
        sDisp.getScalarDisplayQuantity().setRange(new DoubleVector(new double[]{-0.40, 1.30}));
        sDisp.setFillMode(ScalarFillMode.NODE_SMOOTH);

        VectorDisplayer vDisp = sc.getDisplayerManager().createVectorDisplayer("Dean_Vectors");
        vDisp.getInputParts().setObjects(section);
        vDisp.getVectorDisplayQuantity().setFieldFunction(vecVel);
        vDisp.setConstrain(VectorProjectionMode.TANGENTIAL);

        sc.getCurrentView().setInput(
            new DoubleVector(focus),
            new DoubleVector(eye),
            new DoubleVector(new double[]{0.0, 0.0, 1.0}),
            0.032, 1, 30.0
        );
        sc.printAndWait(outPng, 1, 1920, 1080, true, false);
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
