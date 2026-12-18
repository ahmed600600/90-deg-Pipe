// Simcenter STAR-CCM+ Java Macro: Step 04 - V&V Derived Planes, Monitors, Solver & Results Export
// Gates: residuals < 1e-5, mass balance < 0.1%, y+_max < 1.0, dP & Dean vortex match < 2%
// Usage: starccm+ -batch Step04_MonitorsAndSolve.java -np 12 pipeBend_03_setup.sim
package macro;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.Locale;

import star.common.*;
import star.base.neo.*;
import star.base.report.*;
import star.flow.*;
import star.vis.*;

public class Step04_MonitorsAndSolve extends StarMacro {

    private static final String DEFAULT_WORK_DIR = "C:\\Users\\Admin\\Desktop\\90-pipe-star";

    private static final double UB = 1.004;
    private static final double DP_IDELCHIK_PA = 269.26;

    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        File workDir = resolveWorkDir(sim);
        Units meters = (Units) sim.getUnitsManager().getObject("m");

        Region fluid = sim.getRegionManager().getRegion("Fluid");
        Boundary inlet = fluid.getBoundaryManager().getBoundary("inlet");
        Boundary outlet = fluid.getBoundaryManager().getBoundary("outlet");
        Boundary walls = fluid.getBoundaryManager().getBoundary("walls");

        // 1. Create derived cross-sections matching OpenFOAM postProcess/surfaces
        PlaneSection midplane = createPlane(sim, fluid, meters, "midplane_z0",
            new double[]{0.25, 0.075, 0.0}, new double[]{0.0, 0.0, 1.0});
        PlaneSection plane45 = createPlane(sim, fluid, meters, "theta45",
            new double[]{0.3030330086, 0.0219669914, 0.0}, new double[]{0.7071067812, 0.7071067812, 0.0});
        PlaneSection plane90 = createPlane(sim, fluid, meters, "theta90",
            new double[]{0.325, 0.075, 0.0}, new double[]{0.0, 1.0, 0.0});
        PlaneSection plane1D = createPlane(sim, fluid, meters, "out1D",
            new double[]{0.325, 0.125, 0.0}, new double[]{0.0, 1.0, 0.0});
        createPlane(sim, fluid, meters, "out2D",
            new double[]{0.325, 0.175, 0.0}, new double[]{0.0, 1.0, 0.0});

        // Normalized secondary (in-plane) velocity magnitude field functions for Dean vortex V&V
        UserFieldFunction uSec45 = createScalarFF(sim, "U_sec_norm_45", "Secondary Velocity / Ub (theta=45)",
            "sqrt(pow(($$Velocity[0] - $$Velocity[1]) / sqrt(2.0), 2) + pow($$Velocity[2], 2)) / 1.004");
        UserFieldFunction uSec90 = createScalarFF(sim, "U_sec_norm_90", "Secondary Velocity / Ub (post-bend)",
            "sqrt(pow($$Velocity[0], 2) + pow($$Velocity[2], 2)) / 1.004");

        // 2. Create V&V Reports
        FieldFunction pFunc = sim.getFieldFunctionManager().getFunction("StaticPressure");
        FieldFunction pTotFunc = sim.getFieldFunctionManager().getFunction("TotalPressure");
        FieldFunction ypFunc = sim.getFieldFunctionManager().getFunction("WallYplus");

        AreaAverageReport pInAvg = createAreaAvgReport(sim, "p_inlet_avg", pFunc, inlet);
        AreaAverageReport pOutAvg = createAreaAvgReport(sim, "p_outlet_avg", pFunc, outlet);

        MassFlowAverageReport pTotIn = createMassFlowAvgReport(sim, "pTotal_inlet", pTotFunc, inlet);
        MassFlowAverageReport pTotOut = createMassFlowAvgReport(sim, "pTotal_outlet", pTotFunc, outlet);

        MassFlowReport mIn = createMassFlowReport(sim, "massFlow_in", inlet);
        MassFlowReport mOut = createMassFlowReport(sim, "massFlow_out", outlet);

        MaxReport ypMax = createMaxReport(sim, "yPlus_max", ypFunc, walls);
        AreaAverageReport ypAvg = createAreaAvgReport(sim, "yPlus_avg", ypFunc, walls);

        MaxReport dean45 = createMaxReport(sim, "Usec_theta45_max", uSec45, plane45);
        MaxReport dean90 = createMaxReport(sim, "Usec_theta90_max", uSec90, plane90);
        MaxReport dean1D = createMaxReport(sim, "Usec_out1D_max", uSec90, plane1D);

        ExpressionReport dPStaticRep = createExprReport(sim, "dP_static_Pa", "${p_inlet_avg} - ${p_outlet_avg}");
        ExpressionReport dPTotalRep = createExprReport(sim, "dP_total_Pa", "${pTotal_inlet} - ${pTotal_outlet}");
        ExpressionReport dPErrRep = createExprReport(sim, "dP_err_Idelchik_pct",
            "(${dP_total_Pa} - 269.26) / 269.26 * 100.0");
        ExpressionReport massErrRep = createExprReport(sim, "massBalance_err_pct",
            "abs(abs(${massFlow_in}) - abs(${massFlow_out})) / abs(${massFlow_in}) * 100.0");

        // Create monitors & convergence plots for key reports
        createReportMonitorAndPlot(sim, dPTotalRep, "dP_total_monitor", "Pressure Drop Monitor", "Total dP [Pa]");
        createReportMonitorAndPlot(sim, ypMax, "yPlus_max_monitor", "Max Wall y+ Monitor", "y+_max");

        // 3. Initialize solution so residual monitors exist, then attach < 1e-5 stopping criteria
        sim.getSolution().initializeSolution();

        StepStoppingCriterion maxSteps = (StepStoppingCriterion)
            sim.getSolverStoppingCriterionManager().getSolverStoppingCriterion("Maximum Steps");
        maxSteps.setMaximumNumberSteps(1500);

        String[] resNames = {"Continuity", "X-momentum", "Y-momentum", "Z-momentum", "Tke", "Sdr"};
        for (String rName : resNames) {
            if (sim.getMonitorManager().has(rName)) {
                Monitor resMon = sim.getMonitorManager().getMonitor(rName);
                MonitorIterationStoppingCriterion crit = sim.getSolverStoppingCriterionManager()
                    .createIterationStoppingCriterion(resMon);
                crit.getLogicalOption().setSelected(SolverStoppingCriterionLogicalOption.Type.AND);
                ((MonitorIterationStoppingCriterionMinLimitType) crit.getCriterionType()).getLimit().setValue(1.0e-5);
            }
        }

        // 4. Run solver & record exact wall-clock solve time
        long t0 = System.nanoTime();
        sim.getSimulationIterator().run();
        double solveSec = (System.nanoTime() - t0) / 1.0e9;

        FvRepresentation fvRep = (FvRepresentation) sim.getRepresentationManager().getObject("Volume Mesh");
        long cellCount = fvRep.getCellCount();
        int stepsCompleted = sim.getSimulationIterator().getCurrentIteration();

        double dPs = dPStaticRep.getReportMonitorValue();
        double dPt = dPTotalRep.getReportMonitorValue();
        double dPErr = dPErrRep.getReportMonitorValue();
        double mInVal = mIn.getReportMonitorValue();
        double mOutVal = mOut.getReportMonitorValue();
        double mErr = massErrRep.getReportMonitorValue();
        double ypMaxVal = ypMax.getReportMonitorValue();
        double ypAvgVal = ypAvg.getReportMonitorValue();
        double d45 = dean45.getReportMonitorValue();
        double d90 = dean90.getReportMonitorValue();
        double d1D = dean1D.getReportMonitorValue();

        // Keep midplane reference active
        if (midplane == null) {
            throw new RuntimeException("midplane_z0 missing.");
        }

        appendTiming(new File(workDir, "starccm_timings.csv"), "step04_solve_sec", solveSec, cellCount);
        writeSummaryCsv(new File(workDir, "starccm_results_summary.csv"),
            cellCount, stepsCompleted, solveSec, dPs, dPt, dPErr, mInVal, mOutVal, mErr, ypMaxVal, ypAvgVal, d45, d90, d1D);

        File outSim = new File(workDir, "pipeBend_04_solved.sim");
        sim.saveState(outSim.getAbsolutePath());

        sim.println("=== STAR-CCM+ V&V SUMMARY ===");
        sim.println(String.format(Locale.US, "Cells: %d | Steps: %d | Solve Wall Time: %.2f s", cellCount, stepsCompleted, solveSec));
        sim.println(String.format(Locale.US, "dP_static = %.3f Pa | dP_total = %.3f Pa (vs Idelchik %.2f Pa: %+.2f%%)",
            dPs, dPt, DP_IDELCHIK_PA, dPErr));
        sim.println(String.format(Locale.US, "Mass Flow In = %.6e kg/s | Out = %.6e kg/s | Err = %.6f%%",
            mInVal, mOutVal, mErr));
        sim.println(String.format(Locale.US, "Wall y+: max = %.4f | avg = %.4f", ypMaxVal, ypAvgVal));
        sim.println(String.format(Locale.US, "Dean Usec_max/Ub: theta45 = %.4f | theta90 = %.4f | out1D = %.4f",
            d45, d90, d1D));
    }

    private PlaneSection createPlane(Simulation sim, Region fluid, Units units, String name, double[] origin, double[] normal) {
        PlaneSection plane = (PlaneSection) sim.getPartManager().createImplicitPart(
            new NeoObjectVector(new Object[]{fluid}),
            new DoubleVector(normal),
            new DoubleVector(origin),
            0, 1, new DoubleVector(new double[]{0.0})
        );
        plane.setPresentationName(name);
        plane.getOriginCoordinate().setUnits0(units);
        plane.getOriginCoordinate().setUnits1(units);
        plane.getOriginCoordinate().setUnits2(units);
        return plane;
    }

    private UserFieldFunction createScalarFF(Simulation sim, String fnName, String dispName, String expr) {
        FieldFunctionManager ffm = sim.getFieldFunctionManager();
        if (ffm.has(fnName)) ffm.remove(ffm.getObject(fnName));
        if (ffm.has(dispName)) ffm.remove(ffm.getObject(dispName));
        UserFieldFunction ff = ffm.createFieldFunction();
        ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
        ff.setPresentationName(dispName);
        ff.setFunctionName(fnName);
        ff.setDefinition(expr);
        return ff;
    }

    private AreaAverageReport createAreaAvgReport(Simulation sim, String name, FieldFunction ff, NamedObject target) {
        AreaAverageReport r = sim.getReportManager().createReport(AreaAverageReport.class);
        r.setPresentationName(name);
        r.setFieldFunction(ff);
        r.getParts().setObjects(target);
        return r;
    }

    private MassFlowAverageReport createMassFlowAvgReport(Simulation sim, String name, FieldFunction ff, NamedObject target) {
        MassFlowAverageReport r = sim.getReportManager().createReport(MassFlowAverageReport.class);
        r.setPresentationName(name);
        r.setFieldFunction(ff);
        r.getParts().setObjects(target);
        return r;
    }

    private MassFlowReport createMassFlowReport(Simulation sim, String name, NamedObject target) {
        MassFlowReport r = sim.getReportManager().createReport(MassFlowReport.class);
        r.setPresentationName(name);
        r.getParts().setObjects(target);
        return r;
    }

    private MaxReport createMaxReport(Simulation sim, String name, FieldFunction ff, NamedObject target) {
        MaxReport r = sim.getReportManager().createReport(MaxReport.class);
        r.setPresentationName(name);
        r.setFieldFunction(ff);
        r.getParts().setObjects(target);
        return r;
    }

    private ExpressionReport createExprReport(Simulation sim, String name, String expr) {
        ExpressionReport r = sim.getReportManager().createReport(ExpressionReport.class);
        r.setPresentationName(name);
        r.setDefinition(expr);
        return r;
    }

    private void createReportMonitorAndPlot(Simulation sim, Report rep, String monName, String plotTitle, String yTitle) {
        ReportMonitor mon = rep.createMonitor();
        mon.setPresentationName(monName);
        MonitorPlot plot = sim.getPlotManager().createMonitorPlot(new NeoObjectVector(new Object[]{mon}), plotTitle);
        Cartesian2DAxisManager axMgr = (Cartesian2DAxisManager) plot.getAxisManager();
        Cartesian2DAxis yAx = (Cartesian2DAxis) axMgr.getAxis("Left Axis");
        yAx.getTitle().setText(yTitle);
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

    private void appendTiming(File csvFile, String stage, double wallSec, long cells) {
        boolean writeHeader = !csvFile.exists();
        try (PrintWriter pw = new PrintWriter(new FileWriter(csvFile, true))) {
            if (writeHeader) pw.println("stage,wall_sec,cell_count");
            pw.printf(Locale.US, "%s,%.3f,%d%n", stage, wallSec, cells);
        } catch (Exception e) {
            getActiveSimulation().println("Warning: timing write failed: " + e.getMessage());
        }
    }

    private void writeSummaryCsv(File csvFile, long cells, int steps, double solveSec,
                                 double dPs, double dPt, double dPErr,
                                 double mIn, double mOut, double mErr,
                                 double ypMax, double ypAvg,
                                 double d45, double d90, double d1D) {
        boolean writeHeader = !csvFile.exists();
        try (PrintWriter pw = new PrintWriter(new FileWriter(csvFile, true))) {
            if (writeHeader) {
                pw.println("cell_count,iterations,solve_wall_sec,dP_static_Pa,dP_total_Pa,dP_err_Idelchik_pct,"
                    + "massFlow_in_kgs,massFlow_out_kgs,massBalance_err_pct,yPlus_max,yPlus_avg,"
                    + "Usec_theta45_Ub,Usec_theta90_Ub,Usec_out1D_Ub");
            }
            pw.printf(Locale.US, "%d,%d,%.3f,%.4f,%.4f,%.3f,%.8e,%.8e,%.6f,%.4f,%.4f,%.5f,%.5f,%.5f%n",
                cells, steps, solveSec, dPs, dPt, dPErr, mIn, mOut, mErr, ypMax, ypAvg, d45, d90, d1D);
        } catch (Exception e) {
            getActiveSimulation().println("Warning: summary CSV write failed: " + e.getMessage());
        }
    }
}
